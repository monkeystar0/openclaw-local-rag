"""Collections API endpoints."""

from fastapi import APIRouter, Depends, HTTPException

from local_rag.api.deps import get_db
from local_rag.core.db import DatabaseManager
from local_rag.core.models import (
    CollectionCreate,
    CollectionResponse,
    CollectionUpdate,
)

router = APIRouter()


def _to_response(data: dict) -> CollectionResponse:
    return CollectionResponse(
        id=data["id"],
        name=data["name"],
        description=data.get("description", ""),
        embedding_model=data.get("embedding_model", "nomic-embed-text"),
        embedding_provider=data.get("embedding_provider", "ollama"),
        embedding_dimensions=data.get("embedding_dimensions"),
        chunk_size=data.get("chunk_size", 512),
        chunk_overlap=data.get("chunk_overlap", 128),
        chunking_strategy=data.get("chunking_strategy", "sentence"),
        is_active=bool(data.get("is_active", 1)),
        document_count=data.get("document_count", 0),
        created_at=data.get("created_at", ""),
        updated_at=data.get("updated_at", ""),
    )


@router.get("/collections", response_model=list[CollectionResponse])
async def list_collections(
    active_only: bool = False,
    db: DatabaseManager = Depends(get_db),
):
    rows = db.list_collections(active_only=active_only)
    return [_to_response(r) for r in rows]


@router.post("/collections", response_model=CollectionResponse, status_code=201)
async def create_collection(
    body: CollectionCreate,
    db: DatabaseManager = Depends(get_db),
):
    existing = db.get_collection_by_name(body.name)
    if existing:
        raise HTTPException(400, f"Collection '{body.name}' already exists")

    coll = db.create_collection(
        name=body.name,
        description=body.description,
        embedding_model=body.embedding_model,
        embedding_provider=body.embedding_provider,
        chunk_size=body.chunk_size,
        chunk_overlap=body.chunk_overlap,
        chunking_strategy=body.chunking_strategy.value,
    )
    return _to_response(coll)


@router.get("/collections/{collection_id}", response_model=CollectionResponse)
async def get_collection(
    collection_id: str,
    db: DatabaseManager = Depends(get_db),
):
    coll = db.get_collection(collection_id)
    if not coll:
        raise HTTPException(404, "Collection not found")
    docs = db.list_documents(collection_id)
    coll["document_count"] = len(docs)
    return _to_response(coll)


@router.put("/collections/{collection_id}", response_model=CollectionResponse)
async def update_collection(
    collection_id: str,
    body: CollectionUpdate,
    db: DatabaseManager = Depends(get_db),
):
    existing = db.get_collection(collection_id)
    if not existing:
        raise HTTPException(404, "Collection not found")

    updates = body.model_dump(exclude_none=True)
    if "is_active" in updates:
        updates["is_active"] = int(updates["is_active"])
    if "chunking_strategy" in updates:
        updates["chunking_strategy"] = updates["chunking_strategy"].value

    updated = db.update_collection(collection_id, **updates)
    return _to_response(updated)


@router.delete("/collections/{collection_id}", status_code=204)
async def delete_collection(
    collection_id: str,
    db: DatabaseManager = Depends(get_db),
):
    if not db.get_collection(collection_id):
        raise HTTPException(404, "Collection not found")
    db.delete_collection(collection_id)


@router.patch("/collections/{collection_id}/toggle", response_model=CollectionResponse)
async def toggle_collection(
    collection_id: str,
    db: DatabaseManager = Depends(get_db),
):
    coll = db.get_collection(collection_id)
    if not coll:
        raise HTTPException(404, "Collection not found")
    new_active = 0 if coll["is_active"] else 1
    updated = db.update_collection(collection_id, is_active=new_active)
    return _to_response(updated)
