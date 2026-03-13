"""Tests for the database manager."""

import json

import pytest

from local_rag.core.db import DatabaseManager


class TestDatabaseInit:
    def test_creates_db_file(self, tmp_db_path):
        db = DatabaseManager(tmp_db_path)
        db.initialize()
        assert tmp_db_path.exists()

    def test_tables_exist(self, db: DatabaseManager):
        with db.connection() as conn:
            tables = [
                r[0]
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            ]
        assert "collections" in tables
        assert "documents" in tables
        assert "chunks" in tables
        assert "schema_version" in tables

    def test_fts_table_exists(self, db: DatabaseManager):
        with db.connection() as conn:
            tables = [
                r[0]
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            ]
        assert "chunks_fts" in tables


class TestCollectionCRUD:
    def test_create_collection(self, db: DatabaseManager):
        coll = db.create_collection(name="legal-docs", description="Legal documents")
        assert coll["name"] == "legal-docs"
        assert coll["description"] == "Legal documents"
        assert coll["is_active"] == 1
        assert coll["id"]

    def test_get_collection(self, db: DatabaseManager, sample_collection):
        fetched = db.get_collection(sample_collection["id"])
        assert fetched is not None
        assert fetched["name"] == "test-collection"

    def test_get_collection_by_name(self, db: DatabaseManager, sample_collection):
        fetched = db.get_collection_by_name("test-collection")
        assert fetched is not None
        assert fetched["id"] == sample_collection["id"]

    def test_list_collections(self, db: DatabaseManager):
        db.create_collection(name="coll-1")
        db.create_collection(name="coll-2")
        result = db.list_collections()
        assert len(result) >= 2

    def test_update_collection(self, db: DatabaseManager, sample_collection):
        updated = db.update_collection(
            sample_collection["id"], description="Updated description"
        )
        assert updated["description"] == "Updated description"

    def test_toggle_active(self, db: DatabaseManager, sample_collection):
        updated = db.update_collection(sample_collection["id"], is_active=0)
        assert updated["is_active"] == 0
        active_only = db.list_collections(active_only=True)
        assert all(c["id"] != sample_collection["id"] for c in active_only)

    def test_delete_collection(self, db: DatabaseManager, sample_collection):
        assert db.delete_collection(sample_collection["id"])
        assert db.get_collection(sample_collection["id"]) is None

    def test_unique_name_constraint(self, db: DatabaseManager, sample_collection):
        with pytest.raises(Exception):
            db.create_collection(name="test-collection")


class TestDocumentCRUD:
    def test_create_document(self, db: DatabaseManager, sample_collection):
        doc = db.create_document(
            collection_id=sample_collection["id"],
            file_name="test.pdf",
            file_type=".pdf",
            file_size=1024,
        )
        assert doc["file_name"] == "test.pdf"
        assert doc["status"] == "pending"

    def test_list_documents(self, db: DatabaseManager, sample_collection):
        db.create_document(
            collection_id=sample_collection["id"], file_name="a.pdf"
        )
        db.create_document(
            collection_id=sample_collection["id"], file_name="b.pdf"
        )
        docs = db.list_documents(sample_collection["id"])
        assert len(docs) == 2

    def test_update_document_status(self, db: DatabaseManager, sample_collection):
        doc = db.create_document(
            collection_id=sample_collection["id"], file_name="c.pdf"
        )
        updated = db.update_document(doc["id"], status="indexed", chunk_count=5)
        assert updated["status"] == "indexed"
        assert updated["chunk_count"] == 5

    def test_delete_document(self, db: DatabaseManager, sample_collection):
        doc = db.create_document(
            collection_id=sample_collection["id"], file_name="d.pdf"
        )
        assert db.delete_document(doc["id"])
        assert db.get_document(doc["id"]) is None

    def test_cascade_delete(self, db: DatabaseManager, sample_collection):
        doc = db.create_document(
            collection_id=sample_collection["id"], file_name="e.pdf"
        )
        db.insert_chunks(
            document_id=doc["id"],
            collection_id=sample_collection["id"],
            chunks=[{"text": "hello world", "chunk_index": 0, "embedding": [0.1] * 10}],
        )
        db.delete_collection(sample_collection["id"])
        assert db.get_document(doc["id"]) is None


class TestChunkOperations:
    def test_insert_and_get_chunks(self, db: DatabaseManager, sample_collection):
        doc = db.create_document(
            collection_id=sample_collection["id"], file_name="f.pdf"
        )
        count = db.insert_chunks(
            document_id=doc["id"],
            collection_id=sample_collection["id"],
            chunks=[
                {"text": "chunk one", "chunk_index": 0, "embedding": [0.1, 0.2, 0.3]},
                {"text": "chunk two", "chunk_index": 1, "embedding": [0.4, 0.5, 0.6]},
            ],
        )
        assert count == 2
        chunks = db.get_chunks_for_document(doc["id"])
        assert len(chunks) == 2
        assert chunks[0]["text"] == "chunk one"

    def test_fts_search(self, db: DatabaseManager, sample_collection):
        doc = db.create_document(
            collection_id=sample_collection["id"], file_name="g.pdf"
        )
        db.insert_chunks(
            document_id=doc["id"],
            collection_id=sample_collection["id"],
            chunks=[
                {"text": "machine learning algorithms", "chunk_index": 0, "embedding": []},
                {"text": "cooking recipes for dinner", "chunk_index": 1, "embedding": []},
            ],
        )
        results = db.fts_search("machine learning")
        assert len(results) >= 1
        assert "machine" in results[0]["text"].lower()

    def test_fts_search_with_hyphens(self, db: DatabaseManager, sample_collection):
        """Hyphens in queries should not cause 'no such column' FTS5 errors."""
        doc = db.create_document(
            collection_id=sample_collection["id"], file_name="hyphen.pdf"
        )
        db.insert_chunks(
            document_id=doc["id"],
            collection_id=sample_collection["id"],
            chunks=[
                {"text": "cloud verify API documentation", "chunk_index": 0, "embedding": []},
            ],
        )
        results = db.fts_search("cloud-verify-api")
        assert isinstance(results, list)

    def test_fts_search_with_special_chars(self, db: DatabaseManager, sample_collection):
        """Special characters should be stripped, not cause SQL errors."""
        doc = db.create_document(
            collection_id=sample_collection["id"], file_name="special.pdf"
        )
        db.insert_chunks(
            document_id=doc["id"],
            collection_id=sample_collection["id"],
            chunks=[
                {"text": "test parentheses and colons", "chunk_index": 0, "embedding": []},
            ],
        )
        results = db.fts_search("test(stuff):here")
        assert isinstance(results, list)

    def test_brute_force_search(self, db: DatabaseManager, sample_collection):
        doc = db.create_document(
            collection_id=sample_collection["id"], file_name="h.pdf"
        )
        emb_a = [1.0, 0.0, 0.0]
        emb_b = [0.0, 1.0, 0.0]
        db.insert_chunks(
            document_id=doc["id"],
            collection_id=sample_collection["id"],
            chunks=[
                {"text": "topic A", "chunk_index": 0, "embedding": emb_a},
                {"text": "topic B", "chunk_index": 1, "embedding": emb_b},
            ],
        )
        results = db._brute_force_search([1.0, 0.0, 0.0], k=2)
        assert len(results) == 2
        assert results[0]["text"] == "topic A"

    def test_delete_chunks_for_document(self, db: DatabaseManager, sample_collection):
        doc = db.create_document(
            collection_id=sample_collection["id"], file_name="i.pdf"
        )
        db.insert_chunks(
            document_id=doc["id"],
            collection_id=sample_collection["id"],
            chunks=[{"text": "temp", "chunk_index": 0, "embedding": []}],
        )
        deleted = db.delete_chunks_for_document(doc["id"])
        assert deleted == 1
        assert db.get_chunks_for_document(doc["id"]) == []


class TestStats:
    def test_get_stats(self, db: DatabaseManager, sample_collection):
        stats = db.get_stats()
        assert stats["collections"] >= 1
        assert "vec_available" in stats
