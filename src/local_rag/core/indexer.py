"""Indexing service: ties document processing to storage.

Flow: validate -> process (Docling) -> chunk -> embed -> store in
chunks + chunks_vec + chunks_fts -> update document status.
"""

from pathlib import Path

from loguru import logger

from local_rag.core.chunker import ChunkingEngine, get_defaults_for_file_type
from local_rag.core.db import DatabaseManager
from local_rag.core.embedding import EmbeddingManager
from local_rag.core.exporter import MarkdownExporter
from local_rag.core.models import ChunkingStrategy, DocumentStatus
from local_rag.core.processor import DocumentProcessor, file_hash, is_supported


class DocumentIndexResult:
    def __init__(
        self,
        document_id: str,
        chunk_count: int,
        status: str,
        error: str | None = None,
    ):
        self.document_id = document_id
        self.chunk_count = chunk_count
        self.status = status
        self.error = error


class IndexingService:
    """Orchestrates the full document indexing pipeline."""

    def __init__(
        self,
        db: DatabaseManager,
        embedding_manager: EmbeddingManager,
        processor: DocumentProcessor | None = None,
        chunker: ChunkingEngine | None = None,
        exporter: MarkdownExporter | None = None,
    ):
        self._db = db
        self._embedding = embedding_manager
        self._processor = processor or DocumentProcessor()
        self._chunker = chunker or ChunkingEngine()
        self._exporter = exporter or MarkdownExporter()

    async def index_document(
        self,
        file_path: str | Path,
        collection_id: str,
        document_id: str | None = None,
    ) -> DocumentIndexResult:
        path = Path(file_path)

        if not path.exists():
            return DocumentIndexResult(
                document_id=document_id or "",
                chunk_count=0,
                status=DocumentStatus.ERROR,
                error=f"File not found: {path}",
            )

        if not is_supported(path):
            return DocumentIndexResult(
                document_id=document_id or "",
                chunk_count=0,
                status=DocumentStatus.ERROR,
                error=f"Unsupported file format: {path.suffix}",
            )

        collection = self._db.get_collection(collection_id)
        if not collection:
            return DocumentIndexResult(
                document_id=document_id or "",
                chunk_count=0,
                status=DocumentStatus.ERROR,
                error=f"Collection not found: {collection_id}",
            )

        fhash = file_hash(path)

        if document_id is None:
            doc = self._db.create_document(
                collection_id=collection_id,
                file_name=path.name,
                file_type=path.suffix.lower(),
                file_size=path.stat().st_size,
                file_hash=fhash,
            )
            document_id = doc["id"]
        else:
            self._db.delete_chunks_for_document(document_id)

        self._db.update_document(
            document_id, status=DocumentStatus.PROCESSING, file_hash=fhash
        )

        try:
            processed = self._processor.process(path)

            strategy = collection.get("chunking_strategy", "sentence")
            chunk_size = collection.get("chunk_size", 512)
            chunk_overlap = collection.get("chunk_overlap", 128)

            defaults = get_defaults_for_file_type(path.suffix.lower())
            if strategy == "sentence":
                chunk_size = chunk_size or defaults["chunk_size"]
                chunk_overlap = chunk_overlap or defaults["chunk_overlap"]

            chunks = self._chunker.chunk(
                text=processed.text,
                strategy=ChunkingStrategy(strategy),
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
            )

            if not chunks:
                self._db.update_document(
                    document_id,
                    status=DocumentStatus.INDEXED,
                    chunk_count=0,
                )
                return DocumentIndexResult(
                    document_id=document_id,
                    chunk_count=0,
                    status=DocumentStatus.INDEXED,
                )

            texts = [c.text for c in chunks]

            BATCH_SIZE = 32
            all_embeddings: list[list[float]] = []
            for i in range(0, len(texts), BATCH_SIZE):
                batch = texts[i : i + BATCH_SIZE]
                batch_embeddings = await self._embedding.generate_embeddings(
                    batch
                )
                all_embeddings.extend(batch_embeddings)

            chunk_dicts = []
            for i, chunk in enumerate(chunks):
                chunk_dicts.append(
                    {
                        "text": chunk.text,
                        "chunk_index": i,
                        "embedding": all_embeddings[i]
                        if i < len(all_embeddings)
                        else [],
                        "metadata": {
                            **processed.metadata,
                            "chunk_index": i,
                            "total_chunks": len(chunks),
                        },
                    }
                )

            count = self._db.insert_chunks(
                document_id=document_id,
                collection_id=collection_id,
                chunks=chunk_dicts,
            )

            self._db.update_document(
                document_id,
                status=DocumentStatus.INDEXED,
                chunk_count=count,
            )

            logger.info(
                f"Indexed {path.name}: {count} chunks in collection "
                f"'{collection['name']}'"
            )

            try:
                self._exporter.export_document(
                    collection_name=collection["name"],
                    document_name=path.name,
                    chunks=texts,
                )
            except Exception as export_exc:
                logger.warning(f"Markdown export failed for {path.name}: {export_exc}")

            return DocumentIndexResult(
                document_id=document_id,
                chunk_count=count,
                status=DocumentStatus.INDEXED,
            )

        except Exception as exc:
            error_msg = str(exc)
            logger.error(f"Indexing failed for {path.name}: {error_msg}")
            self._db.update_document(
                document_id,
                status=DocumentStatus.ERROR,
                error_message=error_msg,
            )
            return DocumentIndexResult(
                document_id=document_id,
                chunk_count=0,
                status=DocumentStatus.ERROR,
                error=error_msg,
            )
