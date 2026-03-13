"""Tests for the chunking engine."""

from local_rag.core.chunker import ChunkingEngine, get_defaults_for_file_type
from local_rag.core.models import ChunkingStrategy


class TestChunkingEngine:
    def setup_method(self):
        self.engine = ChunkingEngine()

    def test_simple_sentence_chunk(self):
        text = "Hello world. " * 100
        chunks = self.engine.chunk(
            text, ChunkingStrategy.SENTENCE, chunk_size=200, chunk_overlap=50
        )
        assert len(chunks) > 1
        for c in chunks:
            assert c.text.strip()

    def test_empty_text(self):
        chunks = self.engine.chunk("")
        assert chunks == []

    def test_whitespace_only(self):
        chunks = self.engine.chunk("   \n\n  ")
        assert chunks == []

    def test_code_chunk(self):
        code = (
            "def hello():\n    print('hi')\n\n"
            "def world():\n    print('world')\n\n"
            "class Foo:\n    pass\n"
        )
        chunks = self.engine.chunk(
            code, ChunkingStrategy.CODE, chunk_size=50, chunk_overlap=10
        )
        assert len(chunks) >= 1

    def test_row_based_chunk(self):
        csv_text = "name,age\nAlice,30\nBob,25\nCharlie,35\nDiana,28\n"
        chunks = self.engine.chunk(
            csv_text, ChunkingStrategy.ROW_BASED, chunk_size=30, chunk_overlap=0
        )
        assert len(chunks) >= 1
        assert chunks[0].text.startswith("name,age")

    def test_chunk_indices_sequential(self):
        text = "Word " * 500
        chunks = self.engine.chunk(text, chunk_size=100, chunk_overlap=20)
        for i, c in enumerate(chunks):
            assert c.chunk_index == i

    def test_string_strategy(self):
        text = "Some text. " * 50
        chunks = self.engine.chunk(text, strategy="sentence", chunk_size=200)
        assert len(chunks) >= 1


class TestFileTypeDefaults:
    def test_pdf_defaults(self):
        d = get_defaults_for_file_type(".pdf")
        assert d["chunk_size"] == 800
        assert d["strategy"] == "sentence"

    def test_csv_defaults(self):
        d = get_defaults_for_file_type(".csv")
        assert d["strategy"] == "row_based"

    def test_unknown_format(self):
        d = get_defaults_for_file_type(".xyz")
        assert d["chunk_size"] == 512
