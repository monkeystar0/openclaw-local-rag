"""Search API endpoints."""

from fastapi import APIRouter, Depends

from local_rag.api.deps import get_db, get_query_engine
from local_rag.core.db import DatabaseManager
from local_rag.core.models import SearchRequest, SearchResponse, StatsResponse
from local_rag.core.query import HybridQueryEngine

router = APIRouter()


@router.post("/search", response_model=SearchResponse)
async def search(
    body: SearchRequest,
    engine: HybridQueryEngine = Depends(get_query_engine),
):
    return await engine.search(body)


@router.get("/search/stats", response_model=StatsResponse)
async def search_stats(
    db: DatabaseManager = Depends(get_db),
):
    stats = db.get_stats()
    return StatsResponse(**stats)
