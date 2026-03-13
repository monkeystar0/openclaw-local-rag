"""Tests for the MCP server tool functions."""

import pytest

from local_rag.core.db import DatabaseManager
from local_rag import mcp_server


@pytest.fixture
def mcp_db(tmp_path) -> DatabaseManager:
    db = DatabaseManager(tmp_path / "mcp_test.sqlite")
    db.initialize()
    return db


@pytest.fixture(autouse=True)
def patch_mcp_db(mcp_db, monkeypatch):
    """Patch the MCP module's global DB."""
    monkeypatch.setattr(mcp_server, "_db", mcp_db)
    monkeypatch.setattr(mcp_server, "_engine", None)


class TestListCollections:
    @pytest.mark.asyncio
    async def test_empty(self, mcp_db):
        result = await mcp_server.list_rag_collections()
        assert "No collections found" in result

    @pytest.mark.asyncio
    async def test_with_collections(self, mcp_db):
        mcp_db.create_collection(name="legal-docs", description="Legal stuff")
        mcp_db.create_collection(name="projects", description="Project docs")
        result = await mcp_server.list_rag_collections()
        assert "legal-docs" in result
        assert "projects" in result
        assert "ACTIVE" in result


class TestGetDocumentInfo:
    @pytest.mark.asyncio
    async def test_not_found(self, mcp_db):
        result = await mcp_server.get_rag_document_info("nonexistent")
        assert "not found" in result

    @pytest.mark.asyncio
    async def test_with_document(self, mcp_db):
        coll = mcp_db.create_collection(name="info-test")
        doc = mcp_db.create_document(
            collection_id=coll["id"],
            file_name="contract.pdf",
            file_type=".pdf",
            file_size=5000,
        )
        mcp_db.insert_chunks(
            document_id=doc["id"],
            collection_id=coll["id"],
            chunks=[{"text": "First chunk content here", "chunk_index": 0, "embedding": []}],
        )
        mcp_db.update_document(doc["id"], status="indexed", chunk_count=1)

        result = await mcp_server.get_rag_document_info(doc["id"])
        assert "contract.pdf" in result
        assert "info-test" in result
        assert "First chunk" in result
