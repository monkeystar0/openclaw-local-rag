"""Document processor using Docling for format conversion.

Ported from ClawRag/backend/src/core/docling_loader.py patterns.
Supports PDF, DOCX, PPTX, XLSX, HTML, MD, CSV, TXT.
"""

import hashlib
from pathlib import Path

from loguru import logger

from local_rag.core.models import ProcessedDocument

DOCLING_FORMATS = {".pdf", ".docx", ".pptx", ".xlsx", ".html", ".md", ".csv"}
TEXT_FORMATS = {".txt", ".py", ".js", ".ts", ".json", ".yaml", ".yml", ".xml", ".rst"}
ALL_SUPPORTED = DOCLING_FORMATS | TEXT_FORMATS


def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(8192), b""):
            h.update(block)
    return h.hexdigest()


def is_supported(path: Path) -> bool:
    return path.suffix.lower() in ALL_SUPPORTED


class DocumentProcessor:
    """Process documents into text via Docling or plain text fallback."""

    def process(self, file_path: str | Path) -> ProcessedDocument:
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Document not found: {path}")

        ext = path.suffix.lower()
        metadata = {
            "source": str(path),
            "file_name": path.name,
            "file_type": ext,
            "file_size": path.stat().st_size,
            "file_hash": file_hash(path),
        }

        if ext in DOCLING_FORMATS:
            text = self._process_with_docling(path)
            metadata["loader"] = "docling"
        elif ext in TEXT_FORMATS:
            text = path.read_text(encoding="utf-8", errors="replace")
            metadata["loader"] = "text"
        else:
            raise ValueError(f"Unsupported file format: {ext}")

        logger.info(
            f"Processed {path.name}: {len(text)} chars via {metadata['loader']}"
        )
        return ProcessedDocument(text=text, metadata=metadata)

    def _process_with_docling(self, path: Path) -> str:
        try:
            from docling.document_converter import (
                DocumentConverter,
                PdfFormatOption,
            )
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.pipeline_options import PdfPipelineOptions

            pipeline_options = PdfPipelineOptions()
            pipeline_options.generate_picture_images = True
            pipeline_options.generate_table_images = True

            converter = DocumentConverter(
                format_options={
                    InputFormat.PDF: PdfFormatOption(
                        pipeline_options=pipeline_options
                    )
                }
            )
            result = converter.convert(str(path))
            return result.document.export_to_markdown()

        except ImportError:
            logger.warning(
                "Docling not installed; falling back to plain text read"
            )
            return self._fallback_read(path)
        except Exception as exc:
            logger.warning(f"Docling failed for {path.name}: {exc}; using fallback")
            return self._fallback_read(path)

    def _fallback_read(self, path: Path) -> str:
        try:
            return path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return path.read_bytes().decode("utf-8", errors="replace")
