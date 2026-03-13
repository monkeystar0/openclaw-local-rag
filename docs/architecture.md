# Architecture

## Overview

Local RAG is a self-hosted, local-first Retrieval-Augmented Generation (RAG)
management system. It processes documents locally, stores embeddings in SQLite
(with sqlite-vec + FTS5), and provides both a Web UI and an MCP server for AI
agent integration.

## System Architecture

```
                        ┌──────────────────────┐
                        │     Vue.js Web UI    │
                        │   (Collections,      │
                        │    Documents,Search)  │
                        └──────────┬───────────┘
                                   │ HTTP
                                   ▼
         ┌────────────────────────────────────────────┐
         │            FastAPI Backend (:8090)          │
         │  /api/v1/collections  /api/v1/documents    │
         │  /api/v1/search       /health              │
         └──────────┬─────────────────────────────────┘
                    │
    ┌───────────────┼──────────────────┐
    │               │                  │
    ▼               ▼                  ▼
┌────────┐   ┌───────────┐   ┌─────────────────┐
│Processor│   │  Chunker  │   │ Embedding Mgr   │
│(Docling)│   │(Sentence, │   │(Ollama/OpenAI)  │
│         │   │ Semantic, │   │                 │
│         │   │ Code,Row) │   │                 │
└────┬───┘   └─────┬─────┘   └────────┬────────┘
     │              │                  │
     └──────────────┼──────────────────┘
                    │
                    ▼
         ┌──────────────────────┐
         │   SQLite Database    │
         │  ┌───────────────┐   │
         │  │ collections   │   │
         │  │ documents     │   │
         │  │ chunks        │   │
         │  │ chunks_vec    │   │ ◄─── sqlite-vec (cosine distance)
         │  │ chunks_fts    │   │ ◄─── FTS5 (BM25 keyword search)
         │  └───────────────┘   │
         └──────────┬───────────┘
                    │
                    │ (same DB file)
                    ▼
         ┌──────────────────────┐
         │  Python MCP Server   │
         │  (stdio transport)   │
         │  search_rag          │
         │  list_rag_collections│
         │  get_rag_document_info│
         └──────────┬───────────┘
                    │ MCP
                    ▼
         ┌──────────────────────┐
         │     OpenClaw Agent   │
         │  (session memory     │
         │   untouched)         │
         └──────────────────────┘
```

## Data Flow

### Document Ingestion

1. User uploads file via Web UI
2. FastAPI saves to temp directory, creates document record (status: pending)
3. Background task processes file via Docling (PDF/DOCX/etc to Markdown)
4. Text is chunked using the collection's configured strategy
5. Embeddings generated via Ollama/OpenAI
6. Chunks stored in `chunks` table, vectors in `chunks_vec`, text in `chunks_fts`
7. Document status updated to "indexed"

### Search (Hybrid)

1. Query received via Web UI or MCP server
2. Query text embedded using same model as the collection
3. Vector search via sqlite-vec (cosine distance)
4. Keyword search via FTS5 (BM25)
5. Results merged via Reciprocal Rank Fusion (RRF)
   - Default weights: vector=0.7, bm25=0.3
   - Formula: score += weight * (1.0 / (rank + k)), k=60
6. Top-k results returned with scores and metadata

### Graceful Degradation

If sqlite-vec is not available:
- Falls back to brute-force cosine similarity in Python
- FTS5 search continues normally
- System remains fully functional, just slower for large datasets

## SQLite Schema

Six tables total: 3 core tables, 2 virtual tables, 1 metadata table.

- `collections` -- RAG collection metadata and configuration
- `documents` -- uploaded file records with processing status
- `chunks` -- text chunks with JSON-serialized embeddings
- `chunks_vec` -- sqlite-vec virtual table for fast vector search
- `chunks_fts` -- FTS5 virtual table for keyword search
- `schema_version` -- tracks migration version

## Technology Stack

| Component | Technology |
|-----------|-----------|
| Backend | Python 3.12, FastAPI, Pydantic |
| Frontend | Vue.js 3, TypeScript, Pinia, Vite |
| Database | SQLite + sqlite-vec + FTS5 |
| Document Processing | Docling (PDF, Office, HTML, CSV) |
| Embeddings | Ollama (nomic-embed-text) or OpenAI |
| AI Integration | MCP Python SDK (stdio transport) |
| Environment | Pipenv |
| Deployment | Docker, docker-compose |
