"""SQLite database manager with sqlite-vec and FTS5 support."""

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiosqlite
from loguru import logger

_SCHEMA_VERSION = 1

_CORE_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS collections (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    description TEXT DEFAULT '',
    embedding_model TEXT NOT NULL DEFAULT 'nomic-embed-text',
    embedding_provider TEXT NOT NULL DEFAULT 'ollama',
    embedding_dimensions INTEGER,
    chunk_size INTEGER DEFAULT 512,
    chunk_overlap INTEGER DEFAULT 128,
    chunking_strategy TEXT DEFAULT 'sentence',
    is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    collection_id TEXT NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
    file_name TEXT NOT NULL,
    file_type TEXT,
    file_size INTEGER,
    file_hash TEXT,
    chunk_count INTEGER DEFAULT 0,
    status TEXT DEFAULT 'pending',
    error_message TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    collection_id TEXT NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
    text TEXT NOT NULL,
    chunk_index INTEGER,
    metadata TEXT,
    embedding TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_documents_collection ON documents(collection_id);
CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(status);
CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_chunks_collection ON chunks(collection_id);
"""

_FTS_TABLE_SQL = """
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    text,
    chunk_id UNINDEXED,
    collection_id UNINDEXED
);
"""


def generate_id() -> str:
    return uuid.uuid4().hex[:16]


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class DatabaseManager:
    """Manages SQLite database with sqlite-vec and FTS5."""

    def __init__(self, db_path: str | Path):
        self._db_path = Path(db_path).expanduser().resolve()
        self._vec_available = False
        self._sync_conn: sqlite3.Connection | None = None

    @property
    def db_path(self) -> Path:
        return self._db_path

    @property
    def vec_available(self) -> bool:
        return self._vec_available

    def initialize(self) -> None:
        """Create DB directory, tables, and load extensions."""
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self._db_path))
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")

        self._vec_available = self._try_load_vec(conn)
        if self._vec_available:
            logger.info("sqlite-vec extension loaded successfully")
        else:
            logger.warning(
                "sqlite-vec extension not available; "
                "falling back to brute-force cosine similarity"
            )

        conn.executescript(_CORE_TABLES_SQL)
        conn.executescript(_FTS_TABLE_SQL)

        version_row = conn.execute(
            "SELECT version FROM schema_version LIMIT 1"
        ).fetchone()
        if version_row is None:
            conn.execute(
                "INSERT INTO schema_version (version) VALUES (?)",
                (_SCHEMA_VERSION,),
            )

        conn.commit()
        conn.close()
        logger.info(f"Database initialized at {self._db_path}")

    def _try_load_vec(self, conn: sqlite3.Connection) -> bool:
        try:
            import sqlite_vec

            conn.enable_load_extension(True)
            sqlite_vec.load(conn)
            conn.enable_load_extension(False)
            return True
        except Exception as exc:
            logger.debug(f"Could not load sqlite-vec: {exc}")
            return False

    def create_vec_table(self, dimensions: int) -> None:
        """Create or recreate the chunks_vec virtual table for given dimensions."""
        with self.connection() as conn:
            conn.execute("DROP TABLE IF EXISTS chunks_vec")
            if self._vec_available:
                conn.execute(
                    f"CREATE VIRTUAL TABLE chunks_vec USING vec0("
                    f"  id TEXT PRIMARY KEY,"
                    f"  embedding float[{dimensions}]"
                    f")"
                )
                logger.info(
                    f"Created chunks_vec table with {dimensions} dimensions"
                )

    @contextmanager
    def connection(self):
        """Yield a synchronous SQLite connection with extensions loaded."""
        conn = sqlite3.connect(str(self._db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        if self._vec_available:
            self._try_load_vec(conn)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    async def async_connection(self) -> aiosqlite.Connection:
        """Return an async SQLite connection."""
        conn = await aiosqlite.connect(str(self._db_path))
        conn.row_factory = aiosqlite.Row
        await conn.execute("PRAGMA foreign_keys=ON")
        if self._vec_available:
            try:
                import sqlite_vec

                await conn.enable_load_extension(True)
                sqlite_vec.load(conn._connection)
            except Exception:
                pass
        return conn

    # ── Collection CRUD ──────────────────────────────────────────────

    def create_collection(
        self,
        name: str,
        description: str = "",
        embedding_model: str = "nomic-embed-text",
        embedding_provider: str = "ollama",
        embedding_dimensions: int | None = None,
        chunk_size: int = 512,
        chunk_overlap: int = 128,
        chunking_strategy: str = "sentence",
    ) -> dict[str, Any]:
        cid = generate_id()
        now = utcnow_iso()
        with self.connection() as conn:
            conn.execute(
                """INSERT INTO collections
                   (id, name, description, embedding_model, embedding_provider,
                    embedding_dimensions, chunk_size, chunk_overlap,
                    chunking_strategy, is_active, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)""",
                (
                    cid, name, description, embedding_model, embedding_provider,
                    embedding_dimensions, chunk_size, chunk_overlap,
                    chunking_strategy, now, now,
                ),
            )
        return self.get_collection(cid)

    def get_collection(self, collection_id: str) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM collections WHERE id = ?", (collection_id,)
            ).fetchone()
            return dict(row) if row else None

    def get_collection_by_name(self, name: str) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM collections WHERE name = ?", (name,)
            ).fetchone()
            return dict(row) if row else None

    def list_collections(self, active_only: bool = False) -> list[dict[str, Any]]:
        with self.connection() as conn:
            query = "SELECT c.*, COUNT(d.id) as document_count FROM collections c LEFT JOIN documents d ON d.collection_id = c.id"
            if active_only:
                query += " WHERE c.is_active = 1"
            query += " GROUP BY c.id ORDER BY c.created_at DESC"
            rows = conn.execute(query).fetchall()
            return [dict(r) for r in rows]

    def update_collection(
        self, collection_id: str, **kwargs: Any
    ) -> dict[str, Any] | None:
        allowed = {
            "name", "description", "is_active", "chunk_size",
            "chunk_overlap", "chunking_strategy",
        }
        updates = {k: v for k, v in kwargs.items() if k in allowed}
        if not updates:
            return self.get_collection(collection_id)
        updates["updated_at"] = utcnow_iso()
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [collection_id]
        with self.connection() as conn:
            conn.execute(
                f"UPDATE collections SET {set_clause} WHERE id = ?", values
            )
        return self.get_collection(collection_id)

    def delete_collection(self, collection_id: str) -> bool:
        with self.connection() as conn:
            chunk_ids = [
                r[0]
                for r in conn.execute(
                    "SELECT id FROM chunks WHERE collection_id = ?",
                    (collection_id,),
                ).fetchall()
            ]
            if chunk_ids and self._vec_available:
                for cid in chunk_ids:
                    conn.execute("DELETE FROM chunks_vec WHERE id = ?", (cid,))
            for cid in chunk_ids:
                conn.execute(
                    "DELETE FROM chunks_fts WHERE chunk_id = ?", (cid,)
                )
            cursor = conn.execute(
                "DELETE FROM collections WHERE id = ?", (collection_id,)
            )
            return cursor.rowcount > 0

    # ── Document CRUD ────────────────────────────────────────────────

    def create_document(
        self,
        collection_id: str,
        file_name: str,
        file_type: str | None = None,
        file_size: int | None = None,
        file_hash: str | None = None,
    ) -> dict[str, Any]:
        did = generate_id()
        now = utcnow_iso()
        with self.connection() as conn:
            conn.execute(
                """INSERT INTO documents
                   (id, collection_id, file_name, file_type, file_size,
                    file_hash, chunk_count, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, 0, 'pending', ?, ?)""",
                (did, collection_id, file_name, file_type, file_size,
                 file_hash, now, now),
            )
        return self.get_document(did)

    def get_document(self, document_id: str) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM documents WHERE id = ?", (document_id,)
            ).fetchone()
            return dict(row) if row else None

    def list_documents(
        self,
        collection_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM documents WHERE collection_id = ? "
                "ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (collection_id, limit, offset),
            ).fetchall()
            return [dict(r) for r in rows]

    def update_document(
        self, document_id: str, **kwargs: Any
    ) -> dict[str, Any] | None:
        allowed = {"status", "error_message", "chunk_count", "file_hash"}
        updates = {k: v for k, v in kwargs.items() if k in allowed}
        if not updates:
            return self.get_document(document_id)
        updates["updated_at"] = utcnow_iso()
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [document_id]
        with self.connection() as conn:
            conn.execute(
                f"UPDATE documents SET {set_clause} WHERE id = ?", values
            )
        return self.get_document(document_id)

    def delete_document(self, document_id: str) -> bool:
        with self.connection() as conn:
            chunk_ids = [
                r[0]
                for r in conn.execute(
                    "SELECT id FROM chunks WHERE document_id = ?",
                    (document_id,),
                ).fetchall()
            ]
            if chunk_ids and self._vec_available:
                for cid in chunk_ids:
                    conn.execute("DELETE FROM chunks_vec WHERE id = ?", (cid,))
            for cid in chunk_ids:
                conn.execute(
                    "DELETE FROM chunks_fts WHERE chunk_id = ?", (cid,)
                )
            cursor = conn.execute(
                "DELETE FROM documents WHERE id = ?", (document_id,)
            )
            return cursor.rowcount > 0

    # ── Chunk operations ─────────────────────────────────────────────

    def insert_chunks(
        self,
        document_id: str,
        collection_id: str,
        chunks: list[dict[str, Any]],
    ) -> int:
        """Insert chunks with text, embeddings, and metadata.

        Each chunk dict: {text, embedding (list[float]), metadata (dict), chunk_index (int)}
        """
        now = utcnow_iso()
        count = 0
        with self.connection() as conn:
            for chunk in chunks:
                cid = generate_id()
                embedding = chunk.get("embedding", [])
                metadata = chunk.get("metadata", {})
                conn.execute(
                    """INSERT INTO chunks
                       (id, document_id, collection_id, text, chunk_index,
                        metadata, embedding, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        cid, document_id, collection_id, chunk["text"],
                        chunk.get("chunk_index", count),
                        json.dumps(metadata),
                        json.dumps(embedding),
                        now,
                    ),
                )
                if self._vec_available and embedding:
                    conn.execute(
                        "INSERT INTO chunks_vec (id, embedding) VALUES (?, ?)",
                        (cid, json.dumps(embedding)),
                    )
                conn.execute(
                    "INSERT INTO chunks_fts (text, chunk_id, collection_id) "
                    "VALUES (?, ?, ?)",
                    (chunk["text"], cid, collection_id),
                )
                count += 1
        return count

    def get_chunks_for_document(
        self, document_id: str
    ) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM chunks WHERE document_id = ? ORDER BY chunk_index",
                (document_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_chunks_for_document(self, document_id: str) -> int:
        with self.connection() as conn:
            chunk_ids = [
                r[0]
                for r in conn.execute(
                    "SELECT id FROM chunks WHERE document_id = ?",
                    (document_id,),
                ).fetchall()
            ]
            if chunk_ids and self._vec_available:
                for cid in chunk_ids:
                    conn.execute("DELETE FROM chunks_vec WHERE id = ?", (cid,))
            for cid in chunk_ids:
                conn.execute(
                    "DELETE FROM chunks_fts WHERE chunk_id = ?", (cid,)
                )
            cursor = conn.execute(
                "DELETE FROM chunks WHERE document_id = ?", (document_id,)
            )
            return cursor.rowcount

    # ── Search helpers ───────────────────────────────────────────────

    def vector_search(
        self,
        query_embedding: list[float],
        collection_ids: list[str] | None = None,
        k: int = 10,
    ) -> list[dict[str, Any]]:
        """Search using sqlite-vec cosine distance."""
        if not self._vec_available:
            return self._brute_force_search(query_embedding, collection_ids, k)

        with self.connection() as conn:
            base_query = """
                SELECT c.id, c.text, c.document_id, c.collection_id,
                       c.metadata, c.chunk_index,
                       vec_distance_cosine(v.embedding, ?) AS distance
                FROM chunks_vec v
                JOIN chunks c ON c.id = v.id
            """
            params: list[Any] = [json.dumps(query_embedding)]
            if collection_ids:
                placeholders = ",".join("?" * len(collection_ids))
                base_query += f" WHERE c.collection_id IN ({placeholders})"
                params.extend(collection_ids)
            base_query += " ORDER BY distance ASC LIMIT ?"
            params.append(k)

            rows = conn.execute(base_query, params).fetchall()
            results = []
            for row in rows:
                r = dict(row)
                r["score"] = 1.0 - r.pop("distance", 1.0)
                results.append(r)
            return results

    def _brute_force_search(
        self,
        query_embedding: list[float],
        collection_ids: list[str] | None = None,
        k: int = 10,
    ) -> list[dict[str, Any]]:
        """Fallback: compute cosine similarity in Python."""
        with self.connection() as conn:
            query = "SELECT * FROM chunks"
            params: list[Any] = []
            if collection_ids:
                placeholders = ",".join("?" * len(collection_ids))
                query += f" WHERE collection_id IN ({placeholders})"
                params.extend(collection_ids)
            rows = conn.execute(query, params).fetchall()

        results = []
        for row in rows:
            r = dict(row)
            stored = json.loads(r.get("embedding", "[]"))
            if not stored:
                continue
            score = _cosine_similarity(query_embedding, stored)
            r["score"] = score
            results.append(r)

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:k]

    @staticmethod
    def _sanitize_fts_query(raw: str) -> str:
        """Escape FTS5 special characters so raw user input is safe."""
        import re

        stripped = re.sub(r"[^\w\s]", " ", raw, flags=re.UNICODE)
        words = stripped.split()
        if not words:
            return ""
        return " ".join(f'"{w}"' for w in words)

    def fts_search(
        self,
        query: str,
        collection_ids: list[str] | None = None,
        k: int = 10,
    ) -> list[dict[str, Any]]:
        """Search using FTS5 full-text index."""
        safe_query = self._sanitize_fts_query(query)
        if not safe_query:
            return []
        with self.connection() as conn:
            base_query = """
                SELECT f.chunk_id, f.collection_id, f.text,
                       c.document_id, c.metadata, c.chunk_index,
                       bm25(chunks_fts) AS rank
                FROM chunks_fts f
                JOIN chunks c ON c.id = f.chunk_id
                WHERE chunks_fts MATCH ?
            """
            params: list[Any] = [safe_query]
            if collection_ids:
                placeholders = ",".join("?" * len(collection_ids))
                base_query += f" AND f.collection_id IN ({placeholders})"
                params.extend(collection_ids)
            base_query += " ORDER BY rank LIMIT ?"
            params.append(k)

            rows = conn.execute(base_query, params).fetchall()
            results = []
            for row in rows:
                r = dict(row)
                r["id"] = r.pop("chunk_id")
                rank = r.pop("rank", 0)
                r["score"] = -rank
                results.append(r)
            return results

    def get_stats(self) -> dict[str, Any]:
        with self.connection() as conn:
            collections = conn.execute(
                "SELECT COUNT(*) FROM collections"
            ).fetchone()[0]
            documents = conn.execute(
                "SELECT COUNT(*) FROM documents"
            ).fetchone()[0]
            chunks = conn.execute(
                "SELECT COUNT(*) FROM chunks"
            ).fetchone()[0]
        db_size = self._db_path.stat().st_size if self._db_path.exists() else 0
        return {
            "collections": collections,
            "documents": documents,
            "chunks": chunks,
            "database_size_bytes": db_size,
            "vec_available": self._vec_available,
        }


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(x * x for x in b) ** 0.5
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)
