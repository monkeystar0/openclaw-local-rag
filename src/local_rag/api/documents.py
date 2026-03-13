"""Documents API endpoints."""

import tempfile
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Query,
)
from loguru import logger

from local_rag.api.deps import get_db, get_indexing_service
from local_rag.core.db import DatabaseManager
from local_rag.core.indexer import IndexingService
from local_rag.core.models import DocumentDetail, DocumentResponse
from local_rag.core.processor import ALL_SUPPORTED

router = APIRouter()


def _to_response(data: dict) -> DocumentResponse:
    return DocumentResponse(
        id=data["id"],
        collection_id=data["collection_id"],
        file_name=data["file_name"],
        file_type=data.get("file_type"),
        file_size=data.get("file_size"),
        file_hash=data.get("file_hash"),
        chunk_count=data.get("chunk_count", 0),
        status=data.get("status", "pending"),
        error_message=data.get("error_message"),
        created_at=data.get("created_at", ""),
        updated_at=data.get("updated_at", ""),
    )


async def _save_upload(upload: UploadFile, dest: Path) -> None:
    content = await upload.read()
    dest.write_bytes(content)


@router.post(
    "/collections/{collection_id}/documents/upload",
    response_model=list[DocumentResponse],
    status_code=202,
)
async def upload_documents(
    collection_id: str,
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    db: DatabaseManager = Depends(get_db),
    indexer: IndexingService = Depends(get_indexing_service),
):
    coll = db.get_collection(collection_id)
    if not coll:
        raise HTTPException(404, "Collection not found")

    results = []
    for upload in files:
        ext = Path(upload.filename or "").suffix.lower()
        if ext not in ALL_SUPPORTED:
            raise HTTPException(
                400,
                f"Unsupported file type: {ext}. "
                f"Supported: {', '.join(sorted(ALL_SUPPORTED))}",
            )

        tmp_dir = Path(tempfile.mkdtemp(prefix="local-rag-"))
        tmp_path = tmp_dir / (upload.filename or "upload")
        await _save_upload(upload, tmp_path)

        doc = db.create_document(
            collection_id=collection_id,
            file_name=upload.filename or "upload",
            file_type=ext,
            file_size=tmp_path.stat().st_size,
        )
        results.append(_to_response(doc))

        background_tasks.add_task(
            _index_in_background, indexer, str(tmp_path), collection_id, doc["id"]
        )

    return results


async def _index_in_background(
    indexer: IndexingService,
    file_path: str,
    collection_id: str,
    document_id: str,
) -> None:
    try:
        await indexer.index_document(file_path, collection_id, document_id)
    except Exception as exc:
        logger.error(f"Background indexing failed for {document_id}: {exc}")
    finally:
        path = Path(file_path)
        if path.exists():
            path.unlink(missing_ok=True)
        if path.parent.exists() and path.parent.name.startswith("local-rag-"):
            import shutil
            shutil.rmtree(path.parent, ignore_errors=True)


@router.get(
    "/collections/{collection_id}/documents",
    response_model=list[DocumentResponse],
)
async def list_documents(
    collection_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: DatabaseManager = Depends(get_db),
):
    if not db.get_collection(collection_id):
        raise HTTPException(404, "Collection not found")
    docs = db.list_documents(collection_id, limit=limit, offset=offset)
    return [_to_response(d) for d in docs]


@router.get("/documents/{document_id}", response_model=DocumentDetail)
async def get_document(
    document_id: str,
    db: DatabaseManager = Depends(get_db),
):
    doc = db.get_document(document_id)
    if not doc:
        raise HTTPException(404, "Document not found")
    chunks = db.get_chunks_for_document(document_id)
    chunk_previews = [
        {
            "id": c["id"],
            "text": c["text"][:500],
            "chunk_index": c["chunk_index"],
        }
        for c in chunks[:50]
    ]
    return DocumentDetail(**_to_response(doc).model_dump(), chunks=chunk_previews)


@router.delete("/documents/{document_id}", status_code=204)
async def delete_document(
    document_id: str,
    db: DatabaseManager = Depends(get_db),
):
    if not db.get_document(document_id):
        raise HTTPException(404, "Document not found")
    db.delete_document(document_id)


@router.post("/documents/{document_id}/reindex", response_model=DocumentResponse)
async def reindex_document(
    document_id: str,
    background_tasks: BackgroundTasks,
    db: DatabaseManager = Depends(get_db),
    indexer: IndexingService = Depends(get_indexing_service),
):
    doc = db.get_document(document_id)
    if not doc:
        raise HTTPException(404, "Document not found")

    chunks = db.get_chunks_for_document(document_id)
    if not chunks:
        raise HTTPException(400, "No source file available for re-indexing")

    first_chunk = chunks[0] if chunks else None
    if first_chunk:
        import json
        meta = json.loads(first_chunk.get("metadata", "{}"))
        source = meta.get("source")
        if source and Path(source).exists():
            db.update_document(document_id, status="processing")
            background_tasks.add_task(
                _reindex_background, indexer, source, doc["collection_id"], document_id
            )
            updated = db.get_document(document_id)
            return _to_response(updated)

    raise HTTPException(400, "Original source file not found for re-indexing")


async def _reindex_background(
    indexer: IndexingService,
    file_path: str,
    collection_id: str,
    document_id: str,
) -> None:
    try:
        await indexer.index_document(file_path, collection_id, document_id)
    except Exception as exc:
        logger.error(f"Re-indexing failed for {document_id}: {exc}")
