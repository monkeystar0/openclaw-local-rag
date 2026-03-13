"""Hybrid query engine combining sqlite-vec and FTS5 with RRF fusion.

Ported from ClawRag/backend/src/core/retrievers/enhanced_hybrid_retriever.py.
Uses Reciprocal Rank Fusion to merge vector and keyword search results.
"""

import json
import time

from loguru import logger

from local_rag.core.db import DatabaseManager
from local_rag.core.embedding import EmbeddingManager
from local_rag.core.models import SearchRequest, SearchResponse, SearchResult

RRF_K = 60


class HybridQueryEngine:
    """Hybrid search combining vector similarity and FTS5 keyword search."""

    def __init__(
        self,
        db: DatabaseManager,
        embedding_manager: EmbeddingManager,
        vector_weight: float = 0.7,
        bm25_weight: float = 0.3,
    ):
        self._db = db
        self._embedding = embedding_manager
        self._vector_weight = vector_weight
        self._bm25_weight = bm25_weight

    async def search(
        self, request: SearchRequest
    ) -> SearchResponse:
        start = time.perf_counter()
        query = request.query
        collection_ids = request.collection_ids
        k = request.k

        if collection_ids:
            active = self._db.list_collections(active_only=True)
            active_ids = {c["id"] for c in active}
            collection_ids = [
                cid for cid in collection_ids if cid in active_ids
            ]
        else:
            active = self._db.list_collections(active_only=True)
            collection_ids = [c["id"] for c in active] if active else None

        embeddings = await self._embedding.generate_embeddings([query])
        query_embedding = embeddings[0] if embeddings else []

        vector_results = []
        if query_embedding:
            vector_results = self._db.vector_search(
                query_embedding, collection_ids, k=k * 2
            )

        fts_results = self._db.fts_search(query, collection_ids, k=k * 2)

        merged = self._rrf_merge(vector_results, fts_results, k)

        if request.min_relevance > 0:
            merged = [r for r in merged if r["score"] >= request.min_relevance]

        collection_map = {
            c["id"]: c["name"]
            for c in self._db.list_collections()
        }

        results: list[SearchResult] = []
        for item in merged[:k]:
            doc = self._db.get_document(item.get("document_id", ""))
            results.append(
                SearchResult(
                    chunk_id=item.get("id", ""),
                    text=item.get("text", ""),
                    score=round(item.get("score", 0.0), 4),
                    document_id=item.get("document_id"),
                    document_name=doc["file_name"] if doc else None,
                    collection_id=item.get("collection_id"),
                    collection_name=collection_map.get(
                        item.get("collection_id", "")
                    ),
                    metadata=json.loads(item.get("metadata", "{}"))
                    if isinstance(item.get("metadata"), str)
                    else item.get("metadata", {}),
                )
            )

        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.info(
            f"Search '{query[:50]}': {len(results)} results in {elapsed_ms:.1f}ms"
        )
        return SearchResponse(
            query=query,
            results=results,
            total=len(results),
            search_time_ms=round(elapsed_ms, 2),
        )

    def _rrf_merge(
        self,
        vector_results: list[dict],
        fts_results: list[dict],
        k: int,
    ) -> list[dict]:
        """Reciprocal Rank Fusion of vector and FTS results."""
        scores: dict[str, float] = {}
        items: dict[str, dict] = {}

        for rank, item in enumerate(vector_results):
            item_id = item.get("id", "")
            if not item_id:
                continue
            rrf_score = self._vector_weight * (1.0 / (rank + RRF_K))
            scores[item_id] = scores.get(item_id, 0) + rrf_score
            items[item_id] = item

        for rank, item in enumerate(fts_results):
            item_id = item.get("id", "")
            if not item_id:
                continue
            rrf_score = self._bm25_weight * (1.0 / (rank + RRF_K))
            scores[item_id] = scores.get(item_id, 0) + rrf_score
            if item_id not in items:
                items[item_id] = item

        sorted_ids = sorted(scores, key=lambda x: scores[x], reverse=True)
        results = []
        for item_id in sorted_ids[:k]:
            entry = items[item_id].copy()
            entry["score"] = scores[item_id]
            results.append(entry)
        return results
