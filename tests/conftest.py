"""Shared test fixtures."""

import tempfile
from pathlib import Path

import pytest

from local_rag.core.db import DatabaseManager


@pytest.fixture
def tmp_db_path(tmp_path):
    return tmp_path / "test.sqlite"


@pytest.fixture
def db(tmp_db_path) -> DatabaseManager:
    manager = DatabaseManager(tmp_db_path)
    manager.initialize()
    return manager


@pytest.fixture
def sample_collection(db: DatabaseManager) -> dict:
    return db.create_collection(
        name="test-collection",
        description="A test collection",
        embedding_model="nomic-embed-text",
        embedding_provider="ollama",
        embedding_dimensions=768,
    )


@pytest.fixture
def sample_md_file(tmp_path) -> Path:
    md = tmp_path / "sample.md"
    md.write_text(
        "# Test Document\n\n"
        "This is a test document for the local RAG system.\n\n"
        "## Section One\n\n"
        "Some content about the first topic. "
        "It has enough text to form at least one chunk.\n\n"
        "## Section Two\n\n"
        "More content about a second topic. "
        "This section also has meaningful text for chunking purposes.\n"
    )
    return md
