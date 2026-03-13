"""MCP server for OpenClaw integration.

Exposes search_rag, list_rag_collections, and get_rag_document_info tools
over stdio transport. Shares the same SQLite database as the FastAPI backend.

Usage: python -m local_rag.mcp_server
"""

import asyncio
import json

from loguru import logger
from mcp.server.fastmcp import FastMCP

from local_rag.config import get_settings
from local_rag.core.db import DatabaseManager
from local_rag.core.embedding import EmbeddingManager
from local_rag.core.models import SearchRequest
from local_rag.core.query import HybridQueryEngine

mcp = FastMCP(
    "local-rag",
    instructions="Local RAG knowledge base for OpenClaw. Use search_rag to query documents, list_rag_collections to see available collections.",
)

_db: DatabaseManager | None = None
_engine: HybridQueryEngine | None = None


def _get_db() -> DatabaseManager:
    global _db
    if _db is None:
        settings = get_settings()
        _db = DatabaseManager(settings.resolved_database_path)
        _db.initialize()
    return _db


def _get_engine() -> HybridQueryEngine:
    global _engine
    if _engine is None:
        db = _get_db()
        emb = EmbeddingManager()
        _engine = HybridQueryEngine(db=db, embedding_manager=emb)
    return _engine


@mcp.tool()
async def search_rag(
    query: str,
    collection: str | None = None,
    k: int = 5,
) -> str:
    """Search the local RAG knowledge base using hybrid vector + keyword search.

    Returns matching text chunks from indexed documents. Each result includes
    the full chunk text, source document ID, and collection name. Use
    get_rag_document_info(document_id) to retrieve full document details.

    Args:
        query: The question or search query.
        collection: Optional collection name to filter. If omitted, searches all active collections.
        k: Number of results to return (default 5).

    Returns:
        Search results with full chunk text, document IDs, and relevance scores.
    """
    db = _get_db()
    engine = _get_engine()

    collection_ids = None
    if collection:
        coll = db.get_collection_by_name(collection)
        if coll:
            collection_ids = [coll["id"]]
        else:
            return f"Collection '{collection}' not found. Use list_rag_collections to see available collections."

    request = SearchRequest(query=query, collection_ids=collection_ids, k=k)
    response = await engine.search(request)

    if not response.results:
        return f"No results found for: {query}"

    lines = [f"Found {response.total} results for: {query}\n"]
    for i, result in enumerate(response.results, 1):
        lines.append(f"--- Result {i} ---")
        lines.append(f"Score: {result.score:.3f}")
        lines.append(f"Collection: {result.collection_name or 'Unknown'}")
        lines.append(f"Document: {result.document_name or 'Unknown'}")
        lines.append(f"Document ID: {result.document_id or 'N/A'}")
        lines.append(f"Chunk ID: {result.chunk_id}")
        lines.append(f"\n{result.text}\n")

    lines.append(f"Search completed in {response.search_time_ms:.0f}ms")
    lines.append("Tip: use get_rag_document_info(document_id) for full document details.")
    return "\n".join(lines)


@mcp.tool()
async def list_rag_collections() -> str:
    """List all available RAG collections with their IDs and document counts.

    Returns:
        Collection names, IDs, document counts, and descriptions.
    """
    db = _get_db()
    collections = db.list_collections()

    if not collections:
        return "No collections found. Use the Local RAG Web UI (http://localhost:5173) to create collections and upload documents."

    lines = ["Available RAG Collections:\n"]
    for coll in collections:
        status = "ACTIVE" if coll.get("is_active") else "INACTIVE"
        doc_count = coll.get("document_count", 0)
        lines.append(f"- {coll['name']} [{status}]")
        lines.append(f"  ID: {coll['id']}")
        lines.append(f"  Documents: {doc_count}")
        if coll.get("description"):
            lines.append(f"  Description: {coll['description']}")
        lines.append("")

    lines.append("Use search_rag(query, collection='<name>') to search within a specific collection.")
    return "\n".join(lines)


@mcp.tool()
async def get_rag_document_info(document_id: str) -> str:
    """Get the full content of a RAG document by reassembling all its chunks.

    Use this after search_rag to read the complete document content. The
    document_id is provided in search results.

    Args:
        document_id: The document ID (from search_rag results).

    Returns:
        Full document text (all chunks concatenated), plus metadata.
    """
    db = _get_db()
    doc = db.get_document(document_id)
    if not doc:
        return f"Document '{document_id}' not found."

    coll = db.get_collection(doc["collection_id"])
    coll_name = coll["name"] if coll else "Unknown"

    chunks = db.get_chunks_for_document(document_id)

    lines = [
        f"Document: {doc['file_name']}",
        f"Collection: {coll_name}",
        f"Type: {doc.get('file_type', 'unknown')}",
        f"Size: {doc.get('file_size', 0)} bytes",
        f"Status: {doc.get('status', 'unknown')}",
        f"Chunks: {doc.get('chunk_count', len(chunks))}",
        f"Created: {doc.get('created_at', '')}",
        "",
        "--- Full Document Content ---",
        "",
    ]

    for chunk in chunks:
        lines.append(chunk["text"])
        lines.append("")

    return "\n".join(lines)


def main():
    logger.info("Starting Local RAG MCP Server (stdio)")
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
