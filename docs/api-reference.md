# API Reference

Base URL: `http://localhost:8090`

## Health

### GET /health

Returns system health status.

```json
{
  "status": "healthy",
  "database": "/path/to/local_rag.sqlite",
  "vec_available": true,
  "collections": 3,
  "documents": 15,
  "chunks": 142
}
```

## Collections

### GET /api/v1/collections

List all collections.

Query params: `active_only` (bool, default false)

### POST /api/v1/collections

Create a new collection.

```json
{
  "name": "legal-docs",
  "description": "Legal documents and contracts",
  "embedding_model": "nomic-embed-text",
  "embedding_provider": "ollama",
  "chunking_strategy": "sentence",
  "chunk_size": 512,
  "chunk_overlap": 128
}
```

### GET /api/v1/collections/{id}

Get collection details with document count.

### PUT /api/v1/collections/{id}

Update collection properties.

### DELETE /api/v1/collections/{id}

Delete collection and all documents/chunks (cascade).

### PATCH /api/v1/collections/{id}/toggle

Toggle active/inactive status.

## Documents

### POST /api/v1/collections/{id}/documents/upload

Upload files (multipart form data). Returns 202 with pending documents.
Processing happens in the background.

### GET /api/v1/collections/{id}/documents

List documents in a collection. Query params: `limit`, `offset`.

### GET /api/v1/documents/{id}

Get document detail with chunk previews.

### DELETE /api/v1/documents/{id}

Delete document and all its chunks.

### POST /api/v1/documents/{id}/reindex

Re-process and re-index a document from its original source.

## Search

### POST /api/v1/search

Hybrid search across collections.

```json
{
  "query": "What are the termination clauses?",
  "collection_ids": ["abc123"],
  "k": 10,
  "min_relevance": 0.0
}
```

Response:

```json
{
  "query": "What are the termination clauses?",
  "results": [
    {
      "chunk_id": "xyz789",
      "text": "The agreement may be terminated...",
      "score": 0.0234,
      "document_id": "doc456",
      "document_name": "contract.pdf",
      "collection_id": "abc123",
      "collection_name": "legal-docs",
      "metadata": {}
    }
  ],
  "total": 5,
  "search_time_ms": 45.2
}
```

### GET /api/v1/search/stats

Returns index statistics: total collections, documents, chunks, DB size.
