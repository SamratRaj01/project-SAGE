from __future__ import annotations

import logging
from pathlib import Path

from docling_core.types.doc import DoclingDocument

logger = logging.getLogger(__name__)


def validate_pdf(pdf_path: Path) -> None:
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError(f"{pdf_path} is not a .pdf file")
    if pdf_path.stat().st_size == 0:
        raise ValueError(f"{pdf_path} is empty (0 bytes)")


def cache_path_for(pdf_path: Path, processed_dir: Path) -> Path:
    return processed_dir / f"{pdf_path.stem}.json"


def load_document(pdf_path: Path, cache_path: Path, force: bool = False) -> DoclingDocument:
    if cache_path.exists() and not force:
        logger.info("Loading cached Docling JSON %s", cache_path.name)
        return DoclingDocument.load_from_json(cache_path)

    validate_pdf(pdf_path)
    from docling.document_converter import DocumentConverter

    logger.info("Converting %s with Docling...", pdf_path.name)
    result = DocumentConverter().convert(str(pdf_path))
    if result.status.name not in ("SUCCESS", "PARTIAL_SUCCESS"):
        raise RuntimeError(f"Docling conversion failed for {pdf_path}: {result.status}")

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    result.document.save_as_json(cache_path)
    logger.info("Saved Docling JSON to %s", cache_path)
    return result.document


def document_to_markdown(doc: DoclingDocument) -> str:
    markdown = doc.export_to_markdown()
    if not markdown.strip():
        raise ValueError("Docling produced empty markdown. Scanned PDF? Try enabling OCR.")
    return markdown
