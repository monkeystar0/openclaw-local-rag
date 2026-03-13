"""Chunking engine with multiple strategies.

Ported from ClawRag/backend/src/core/indexing_service.py and ingest_config.py.
Strategies: sentence, semantic, code, row_based.
"""

from loguru import logger

from local_rag.core.models import Chunk, ChunkingStrategy

FILE_TYPE_DEFAULTS: dict[str, dict] = {
    ".pdf":  {"chunk_size": 800, "chunk_overlap": 120, "strategy": "sentence"},
    ".docx": {"chunk_size": 600, "chunk_overlap": 100, "strategy": "sentence"},
    ".pptx": {"chunk_size": 600, "chunk_overlap": 100, "strategy": "sentence"},
    ".xlsx": {"chunk_size": 500, "chunk_overlap": 50,  "strategy": "row_based"},
    ".html": {"chunk_size": 500, "chunk_overlap": 80,  "strategy": "sentence"},
    ".md":   {"chunk_size": 400, "chunk_overlap": 60,  "strategy": "sentence"},
    ".csv":  {"chunk_size": 500, "chunk_overlap": 50,  "strategy": "row_based"},
    ".txt":  {"chunk_size": 512, "chunk_overlap": 100, "strategy": "sentence"},
    ".py":   {"chunk_size": 256, "chunk_overlap": 40,  "strategy": "code"},
    ".js":   {"chunk_size": 256, "chunk_overlap": 40,  "strategy": "code"},
    ".ts":   {"chunk_size": 256, "chunk_overlap": 40,  "strategy": "code"},
}


def get_defaults_for_file_type(file_type: str) -> dict:
    return FILE_TYPE_DEFAULTS.get(
        file_type,
        {"chunk_size": 512, "chunk_overlap": 128, "strategy": "sentence"},
    )


class ChunkingEngine:
    """Split text into chunks using various strategies."""

    def chunk(
        self,
        text: str,
        strategy: ChunkingStrategy | str = ChunkingStrategy.SENTENCE,
        chunk_size: int = 512,
        chunk_overlap: int = 128,
    ) -> list[Chunk]:
        if isinstance(strategy, str):
            strategy = ChunkingStrategy(strategy)

        if not text.strip():
            return []

        if strategy == ChunkingStrategy.SENTENCE:
            return self._sentence_chunk(text, chunk_size, chunk_overlap)
        elif strategy == ChunkingStrategy.SEMANTIC:
            return self._semantic_chunk(text, chunk_size, chunk_overlap)
        elif strategy == ChunkingStrategy.CODE:
            return self._code_chunk(text, chunk_size, chunk_overlap)
        elif strategy == ChunkingStrategy.ROW_BASED:
            return self._row_based_chunk(text, chunk_size, chunk_overlap)
        else:
            return self._sentence_chunk(text, chunk_size, chunk_overlap)

    def _sentence_chunk(
        self, text: str, chunk_size: int, overlap: int
    ) -> list[Chunk]:
        """Split by sentence boundaries with overlap."""
        try:
            from llama_index.core.node_parser import SentenceSplitter

            splitter = SentenceSplitter(
                chunk_size=chunk_size, chunk_overlap=overlap
            )
            splits = splitter.split_text(text)
            return [
                Chunk(text=s, chunk_index=i)
                for i, s in enumerate(splits)
                if s.strip()
            ]
        except ImportError:
            logger.debug("llama-index not available; using simple splitter")
            return self._simple_chunk(text, chunk_size, overlap)

    def _semantic_chunk(
        self, text: str, chunk_size: int, overlap: int
    ) -> list[Chunk]:
        """Semantic chunking via llama-index; falls back to sentence."""
        try:
            from llama_index.core.node_parser import SentenceSplitter

            splitter = SentenceSplitter(
                chunk_size=chunk_size, chunk_overlap=overlap
            )
            splits = splitter.split_text(text)
            return [
                Chunk(text=s, chunk_index=i)
                for i, s in enumerate(splits)
                if s.strip()
            ]
        except ImportError:
            return self._simple_chunk(text, chunk_size, overlap)

    def _code_chunk(
        self, text: str, chunk_size: int, overlap: int
    ) -> list[Chunk]:
        """Split code by function/class boundaries, falling back to line-based."""
        lines = text.split("\n")
        chunks: list[Chunk] = []
        current_lines: list[str] = []
        current_size = 0

        for line in lines:
            line_len = len(line) + 1
            is_boundary = (
                line.startswith("def ")
                or line.startswith("class ")
                or line.startswith("function ")
                or line.startswith("async def ")
                or line.startswith("export ")
            )
            if is_boundary and current_size > chunk_size // 2:
                chunk_text = "\n".join(current_lines)
                if chunk_text.strip():
                    chunks.append(
                        Chunk(text=chunk_text, chunk_index=len(chunks))
                    )
                overlap_lines = max(1, overlap // 40)
                current_lines = current_lines[-overlap_lines:]
                current_size = sum(len(l) + 1 for l in current_lines)

            current_lines.append(line)
            current_size += line_len

            if current_size >= chunk_size:
                chunk_text = "\n".join(current_lines)
                if chunk_text.strip():
                    chunks.append(
                        Chunk(text=chunk_text, chunk_index=len(chunks))
                    )
                overlap_lines = max(1, overlap // 40)
                current_lines = current_lines[-overlap_lines:]
                current_size = sum(len(l) + 1 for l in current_lines)

        if current_lines:
            chunk_text = "\n".join(current_lines)
            if chunk_text.strip():
                chunks.append(Chunk(text=chunk_text, chunk_index=len(chunks)))

        return chunks

    def _row_based_chunk(
        self, text: str, chunk_size: int, overlap: int
    ) -> list[Chunk]:
        """Split tabular data by rows."""
        lines = text.split("\n")
        header = lines[0] if lines else ""
        chunks: list[Chunk] = []
        current_lines: list[str] = [header] if header else []
        current_size = len(header) + 1

        for line in lines[1:]:
            line_len = len(line) + 1
            if current_size + line_len > chunk_size and len(current_lines) > 1:
                chunks.append(
                    Chunk(
                        text="\n".join(current_lines),
                        chunk_index=len(chunks),
                    )
                )
                current_lines = [header] if header else []
                current_size = len(header) + 1

            current_lines.append(line)
            current_size += line_len

        if len(current_lines) > (1 if header else 0):
            chunks.append(
                Chunk(text="\n".join(current_lines), chunk_index=len(chunks))
            )

        return chunks

    def _simple_chunk(
        self, text: str, chunk_size: int, overlap: int
    ) -> list[Chunk]:
        """Character-based splitting as ultimate fallback."""
        chunks: list[Chunk] = []
        start = 0
        while start < len(text):
            end = start + chunk_size
            chunk_text = text[start:end]
            if chunk_text.strip():
                chunks.append(Chunk(text=chunk_text, chunk_index=len(chunks)))
            start = end - overlap if overlap < chunk_size else end
        return chunks
