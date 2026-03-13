"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from local_rag.api import deps
from local_rag.api.collections import router as collections_router
from local_rag.api.documents import router as documents_router
from local_rag.api.search import router as search_router
from local_rag.config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info(f"Starting Local RAG API ({settings.environment.value})")
    try:
        await deps.startup()
        logger.info("All services initialized")
    except Exception as exc:
        logger.warning(f"Startup warning (embedding validation): {exc}")
    yield
    deps.shutdown()
    logger.info("Local RAG API shut down")


app = FastAPI(
    title="Local RAG Management API",
    version="0.1.0",
    description="Local-first RAG system with SQLite, sqlite-vec, and FTS5",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(collections_router, prefix="/api/v1", tags=["collections"])
app.include_router(documents_router, prefix="/api/v1", tags=["documents"])
app.include_router(search_router, prefix="/api/v1", tags=["search"])


@app.get("/health")
async def health():
    try:
        db = deps.get_db()
        stats = db.get_stats()
        return {
            "status": "healthy",
            "database": str(db.db_path),
            "vec_available": stats["vec_available"],
            "collections": stats["collections"],
            "documents": stats["documents"],
            "chunks": stats["chunks"],
        }
    except Exception as exc:
        return {"status": "unhealthy", "error": str(exc)}
