"""Tests for the Search API."""

import pytest
from fastapi.testclient import TestClient

from local_rag.api import deps
from local_rag.core.db import DatabaseManager


@pytest.fixture
def api_db(tmp_path) -> DatabaseManager:
    db = DatabaseManager(tmp_path / "search_api_test.sqlite")
    db.initialize()
    return db


@pytest.fixture
def client(api_db):
    deps._db = api_db
    deps._embedding = None
    deps._query_engine = None
    deps._indexer = None

    from main import app

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c

    deps._db = None


class TestSearchAPI:
    def test_stats_empty(self, client):
        resp = client.get("/api/v1/search/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert data["collections"] == 0
        assert data["documents"] == 0
        assert data["chunks"] == 0

    def test_stats_with_data(self, client, api_db):
        coll = api_db.create_collection(name="stats-test")
        doc = api_db.create_document(
            collection_id=coll["id"], file_name="s.md"
        )
        api_db.insert_chunks(
            document_id=doc["id"],
            collection_id=coll["id"],
            chunks=[{"text": "test data", "chunk_index": 0, "embedding": []}],
        )
        resp = client.get("/api/v1/search/stats")
        data = resp.json()
        assert data["collections"] == 1
        assert data["chunks"] == 1

    def test_health_endpoint(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "healthy"
