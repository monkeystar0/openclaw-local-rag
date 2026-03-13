"""Export indexed documents as markdown for OpenClaw memory search integration.

When a document is indexed, this module writes a markdown file to the export
directory. OpenClaw's builtin memory search picks up files via its
``memory.search.extraPaths`` config, keeping RAG content available to the agent.
"""

import re
from pathlib import Path

from loguru import logger

from local_rag.config import Settings, get_settings

_SAFE_FILENAME_RE = re.compile(r"[^\w\s\-.]")


def _safe_filename(name: str) -> str:
    cleaned = _SAFE_FILENAME_RE.sub("_", name)
    return cleaned.strip("_") or "document"


class MarkdownExporter:
    """Write indexed chunk text as markdown files for external consumers."""

    def __init__(self, settings: Settings | None = None):
        cfg = settings or get_settings()
        self._export_dir = cfg.resolved_database_path.parent / "exports"

    @property
    def export_dir(self) -> Path:
        return self._export_dir

    def export_document(
        self,
        *,
        collection_name: str,
        document_name: str,
        chunks: list[str],
    ) -> Path:
        col_dir = self._export_dir / _safe_filename(collection_name)
        col_dir.mkdir(parents=True, exist_ok=True)

        stem = Path(document_name).stem
        out_path = col_dir / f"{_safe_filename(stem)}.md"

        lines = [
            f"# {document_name}",
            "",
            f"> Collection: {collection_name}",
            "",
            "---",
            "",
        ]
        for chunk in chunks:
            lines.append(chunk.strip())
            lines.append("")

        out_path.write_text("\n".join(lines), encoding="utf-8")
        logger.debug(f"Exported {document_name} -> {out_path}")
        return out_path

    def remove_document(
        self, *, collection_name: str, document_name: str
    ) -> None:
        stem = Path(document_name).stem
        target = (
            self._export_dir
            / _safe_filename(collection_name)
            / f"{_safe_filename(stem)}.md"
        )
        if target.exists():
            target.unlink()
            logger.debug(f"Removed export: {target}")

    def remove_collection(self, collection_name: str) -> None:
        col_dir = self._export_dir / _safe_filename(collection_name)
        if col_dir.exists():
            import shutil

            shutil.rmtree(col_dir)
            logger.debug(f"Removed export collection dir: {col_dir}")
