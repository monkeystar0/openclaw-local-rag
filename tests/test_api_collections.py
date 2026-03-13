"""Tests for the Collections API."""

import pytest
from fastapi.testclient import TestClient

from local_rag.api import deps
from local_rag.core.db import DatabaseManager


@pytest.fixture
def api_db(tmp_path) -> DatabaseManager:
    db = DatabaseManager(tmp_path / "api_test.sqlite")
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


class TestCollectionsAPI:
    def test_list_empty(self, client):
        resp = client.get("/api/v1/collections")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_create_collection(self, client):
        resp = client.post(
            "/api/v1/collections",
            json={"name": "legal-docs", "description": "Legal documents"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "legal-docs"
        assert data["is_active"] is True

    def test_create_duplicate_rejected(self, client):
        client.post("/api/v1/collections", json={"name": "dup-test"})
        resp = client.post("/api/v1/collections", json={"name": "dup-test"})
        assert resp.status_code == 400

    def test_get_collection(self, client):
        create = client.post(
            "/api/v1/collections", json={"name": "get-test"}
        )
        cid = create.json()["id"]
        resp = client.get(f"/api/v1/collections/{cid}")
        assert resp.status_code == 200
        assert resp.json()["name"] == "get-test"

    def test_get_nonexistent(self, client):
        resp = client.get("/api/v1/collections/nonexistent")
        assert resp.status_code == 404

    def test_update_collection(self, client):
        create = client.post(
            "/api/v1/collections", json={"name": "upd-test"}
        )
        cid = create.json()["id"]
        resp = client.put(
            f"/api/v1/collections/{cid}",
            json={"description": "Updated!"},
        )
        assert resp.status_code == 200
        assert resp.json()["description"] == "Updated!"

    def test_delete_collection(self, client):
        create = client.post(
            "/api/v1/collections", json={"name": "del-test"}
        )
        cid = create.json()["id"]
        resp = client.delete(f"/api/v1/collections/{cid}")
        assert resp.status_code == 204
        resp = client.get(f"/api/v1/collections/{cid}")
        assert resp.status_code == 404

    def test_toggle_collection(self, client):
        create = client.post(
            "/api/v1/collections", json={"name": "toggle-test"}
        )
        cid = create.json()["id"]
        resp = client.patch(f"/api/v1/collections/{cid}/toggle")
        assert resp.status_code == 200
        assert resp.json()["is_active"] is False
        resp = client.patch(f"/api/v1/collections/{cid}/toggle")
        assert resp.json()["is_active"] is True

    def test_list_active_only(self, client):
        client.post("/api/v1/collections", json={"name": "active-1"})
        create2 = client.post(
            "/api/v1/collections", json={"name": "inactive-1"}
        )
        client.patch(f"/api/v1/collections/{create2.json()['id']}/toggle")
        resp = client.get("/api/v1/collections?active_only=true")
        names = [c["name"] for c in resp.json()]
        assert "active-1" in names
        assert "inactive-1" not in names
