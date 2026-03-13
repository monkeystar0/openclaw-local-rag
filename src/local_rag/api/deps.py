"""FastAPI dependency injection for shared services."""

from functools import lru_cache

from local_rag.config import Settings, get_settings
from local_rag.core.chunker import ChunkingEngine
from local_rag.core.db import DatabaseManager
from local_rag.core.embedding import EmbeddingManager
from local_rag.core.indexer import IndexingService
from local_rag.core.processor import DocumentProcessor
from local_rag.core.query import HybridQueryEngine

_db: DatabaseManager | None = None
_embedding: EmbeddingManager | None = None
_query_engine: HybridQueryEngine | None = None
_indexer: IndexingService | None = None


def get_db() -> DatabaseManager:
    global _db
    if _db is None:
        settings = get_settings()
        _db = DatabaseManager(settings.resolved_database_path)
        _db.initialize()
    return _db


def get_embedding_manager() -> EmbeddingManager:
    global _embedding
    if _embedding is None:
        _embedding = EmbeddingManager()
    return _embedding


def get_query_engine() -> HybridQueryEngine:
    global _query_engine
    if _query_engine is None:
        _query_engine = HybridQueryEngine(
            db=get_db(),
            embedding_manager=get_embedding_manager(),
        )
    return _query_engine


def get_indexing_service() -> IndexingService:
    global _indexer
    if _indexer is None:
        _indexer = IndexingService(
            db=get_db(),
            embedding_manager=get_embedding_manager(),
            processor=DocumentProcessor(),
            chunker=ChunkingEngine(),
        )
    return _indexer


async def startup() -> None:
    """Initialize services on application startup."""
    db = get_db()
    emb = get_embedding_manager()
    await emb.validate()
    dims = await emb.get_dimensions()
    db.create_vec_table(dims)


def shutdown() -> None:
    """Cleanup on shutdown."""
    global _db, _embedding, _query_engine, _indexer
    _db = None
    _embedding = None
    _query_engine = None
    _indexer = None
