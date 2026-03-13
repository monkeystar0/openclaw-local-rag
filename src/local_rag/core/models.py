"""Pydantic models for the local RAG system."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ChunkingStrategy(str, Enum):
    SENTENCE = "sentence"
    SEMANTIC = "semantic"
    CODE = "code"
    ROW_BASED = "row_based"


class DocumentStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    INDEXED = "indexed"
    ERROR = "error"


# ── Collection schemas ───────────────────────────────────────────────

class CollectionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str = ""
    embedding_model: str = "nomic-embed-text"
    embedding_provider: str = "ollama"
    chunk_size: int = Field(default=512, ge=64, le=4096)
    chunk_overlap: int = Field(default=128, ge=0, le=2048)
    chunking_strategy: ChunkingStrategy = ChunkingStrategy.SENTENCE


class CollectionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    is_active: bool | None = None
    chunk_size: int | None = Field(default=None, ge=64, le=4096)
    chunk_overlap: int | None = Field(default=None, ge=0, le=2048)
    chunking_strategy: ChunkingStrategy | None = None


class CollectionResponse(BaseModel):
    id: str
    name: str
    description: str
    embedding_model: str
    embedding_provider: str
    embedding_dimensions: int | None
    chunk_size: int
    chunk_overlap: int
    chunking_strategy: str
    is_active: bool
    document_count: int = 0
    created_at: str
    updated_at: str


# ── Document schemas ─────────────────────────────────────────────────

class DocumentResponse(BaseModel):
    id: str
    collection_id: str
    file_name: str
    file_type: str | None
    file_size: int | None
    file_hash: str | None
    chunk_count: int
    status: str
    error_message: str | None
    created_at: str
    updated_at: str


class DocumentDetail(DocumentResponse):
    chunks: list[dict[str, Any]] = []


# ── Search schemas ───────────────────────────────────────────────────

class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    collection_ids: list[str] | None = None
    k: int = Field(default=10, ge=1, le=100)
    min_relevance: float = Field(default=0.0, ge=0.0, le=1.0)


class SearchResult(BaseModel):
    chunk_id: str
    text: str
    score: float
    document_id: str | None = None
    document_name: str | None = None
    collection_id: str | None = None
    collection_name: str | None = None
    metadata: dict[str, Any] = {}


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResult]
    total: int
    search_time_ms: float = 0.0


# ── Stats ────────────────────────────────────────────────────────────

class StatsResponse(BaseModel):
    collections: int
    documents: int
    chunks: int
    database_size_bytes: int
    vec_available: bool


# ── Chunk (internal) ─────────────────────────────────────────────────

class Chunk(BaseModel):
    text: str
    chunk_index: int = 0
    metadata: dict[str, Any] = {}
    embedding: list[float] = []


class ProcessedDocument(BaseModel):
    text: str
    metadata: dict[str, Any] = {}
