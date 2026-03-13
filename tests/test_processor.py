"""Tests for the document processor."""

from pathlib import Path

import pytest

from local_rag.core.processor import DocumentProcessor, file_hash, is_supported


class TestDocumentProcessor:
    def setup_method(self):
        self.processor = DocumentProcessor()

    def test_process_markdown(self, sample_md_file):
        result = self.processor.process(sample_md_file)
        assert "Test Document" in result.text
        assert result.metadata["file_type"] == ".md"
        assert result.metadata["file_name"] == "sample.md"
        assert result.metadata["loader"] == "docling" or result.metadata["loader"] == "text"

    def test_process_txt(self, tmp_path):
        txt = tmp_path / "readme.txt"
        txt.write_text("Hello, this is a text file.")
        result = self.processor.process(txt)
        assert "Hello" in result.text
        assert result.metadata["loader"] == "text"

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            self.processor.process("/nonexistent/file.md")

    def test_unsupported_format(self, tmp_path):
        bad = tmp_path / "data.xyz"
        bad.write_text("data")
        with pytest.raises(ValueError, match="Unsupported"):
            self.processor.process(bad)


class TestHelpers:
    def test_file_hash_deterministic(self, tmp_path):
        f = tmp_path / "test.txt"
        f.write_text("hello")
        h1 = file_hash(f)
        h2 = file_hash(f)
        assert h1 == h2
        assert len(h1) == 64

    def test_is_supported(self, tmp_path):
        assert is_supported(Path("doc.pdf"))
        assert is_supported(Path("code.py"))
        assert not is_supported(Path("image.png"))
