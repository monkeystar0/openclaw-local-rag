"""Tests for the Documents API."""

import io

import pytest
from fastapi.testclient import TestClient

from local_rag.api import deps
from local_rag.core.db import DatabaseManager


@pytest.fixture
def api_db(tmp_path) -> DatabaseManager:
    db = DatabaseManager(tmp_path / "doc_api_test.sqlite")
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


@pytest.fixture
def collection_id(client) -> str:
    resp = client.post(
        "/api/v1/collections", json={"name": "doc-test-coll"}
    )
    return resp.json()["id"]


class TestDocumentsAPI:
    def test_list_empty(self, client, collection_id):
        resp = client.get(f"/api/v1/collections/{collection_id}/documents")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_upload_unsupported_type(self, client, collection_id):
        file = io.BytesIO(b"data")
        resp = client.post(
            f"/api/v1/collections/{collection_id}/documents/upload",
            files=[("files", ("bad.xyz", file, "application/octet-stream"))],
        )
        assert resp.status_code == 400

    def test_upload_markdown(self, client, collection_id):
        content = b"# Hello\n\nThis is a test document."
        resp = client.post(
            f"/api/v1/collections/{collection_id}/documents/upload",
            files=[("files", ("test.md", io.BytesIO(content), "text/markdown"))],
        )
        assert resp.status_code == 202
        data = resp.json()
        assert len(data) == 1
        assert data[0]["file_name"] == "test.md"
        assert data[0]["status"] == "pending"

    def test_collection_not_found(self, client):
        resp = client.get("/api/v1/collections/nonexistent/documents")
        assert resp.status_code == 404

    def test_delete_document(self, client, collection_id, api_db):
        doc = api_db.create_document(
            collection_id=collection_id, file_name="del-me.md"
        )
        resp = client.delete(f"/api/v1/documents/{doc['id']}")
        assert resp.status_code == 204

    def test_get_document_detail(self, client, collection_id, api_db):
        doc = api_db.create_document(
            collection_id=collection_id, file_name="detail.md"
        )
        api_db.insert_chunks(
            document_id=doc["id"],
            collection_id=collection_id,
            chunks=[{"text": "chunk one", "chunk_index": 0, "embedding": []}],
        )
        resp = client.get(f"/api/v1/documents/{doc['id']}")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["chunks"]) == 1
