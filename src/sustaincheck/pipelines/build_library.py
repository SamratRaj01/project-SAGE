from __future__ import annotations

import logging
from pathlib import Path

from sustaincheck.config import Settings
from sustaincheck.embeddings.embedder import Embedder
from sustaincheck.ingestion.chunker import DocumentChunker
from sustaincheck.ingestion.parser import cache_path_for, load_document
from sustaincheck.schemas import IngestResult
from sustaincheck.store.chroma_store import ChromaVectorStore

logger = logging.getLogger(__name__)


def source_name(pdf_path: Path) -> str:
    return pdf_path.stem


def discover_reports(settings: Settings) -> list[Path]:
    # a cached JSON without its PDF still counts
    raw, processed = settings.paths.raw_dir, settings.paths.processed_dir
    stems = {p.stem for p in raw.glob("*.pdf")} | {p.stem for p in processed.glob("*.json")}
    return [raw / f"{stem}.pdf" for stem in sorted(stems)]


def ingest_report(
    pdf_path: Path,
    settings: Settings,
    chunker: DocumentChunker,
    embedder: Embedder,
    store: ChromaVectorStore,
    force: bool | None = None,
) -> IngestResult:
    force = settings.ingestion.force_rebuild if force is None else force
    source = source_name(pdf_path)
    logger.info("Ingesting %s", source)

    doc = load_document(pdf_path, cache_path_for(pdf_path, settings.paths.processed_dir), force)
    chunks = chunker.build_chunks(doc, source)
    logger.info("%d chunks", len(chunks))

    if not force and set(store.get_ids(source)) == {c.id for c in chunks}:
        logger.info("%s already embedded (%d chunks), skipping", source, len(chunks))
        return IngestResult(source=source, num_chunks=len(chunks), skipped=True)

    embeddings = embedder.embed_documents([c.text for c in chunks], show_progress=True)
    store.replace_source(chunks, embeddings)
    return IngestResult(source=source, num_chunks=len(chunks), skipped=False)


def ingest_reports(
    pdf_paths: list[Path],
    settings: Settings,
    chunker: DocumentChunker,
    embedder: Embedder,
    store: ChromaVectorStore,
    force: bool | None = None,
) -> list[IngestResult]:
    if not pdf_paths:
        raise FileNotFoundError(
            f"No reports found. Put PDFs in {settings.paths.raw_dir} "
            f"(or cached Docling JSON in {settings.paths.processed_dir})."
        )
    return [ingest_report(p, settings, chunker, embedder, store, force) for p in pdf_paths]
