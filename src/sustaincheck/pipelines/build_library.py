from __future__ import annotations

import logging
from pathlib import Path

from sustaincheck.config import Settings
from sustaincheck.ingestion.parser import cache_path_for, load_document
from sustaincheck.ingestion.reports import load_reports
from sustaincheck.interfaces import Chunker, Embedder, VectorStore
from sustaincheck.schemas import IngestResult, ReportInfo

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
    report: ReportInfo,
    settings: Settings,
    chunker: Chunker,
    embedder: Embedder,
    store: VectorStore,
    force: bool | None = None,
) -> IngestResult:
    force = settings.ingestion.force_rebuild if force is None else force
    source = report.source
    logger.info("Ingesting %s", source)

    doc = load_document(pdf_path, cache_path_for(pdf_path, settings.paths.processed_dir), force)
    chunks = chunker.build_chunks(doc, report)
    logger.info("%d chunks", len(chunks))

    # metadata too, not just ids: an edited reports.yaml or chunking change must re-embed
    fresh = {c.id: (c.text, c.metadata()) for c in chunks}
    if not force and store.get_records(source) == fresh:
        logger.info("%s already embedded (%d chunks), skipping", source, len(chunks))
        return IngestResult(source=source, num_chunks=len(chunks), skipped=True)

    embeddings = embedder.embed_documents([c.search_text() for c in chunks], show_progress=True)
    store.replace_source(chunks, embeddings)
    return IngestResult(source=source, num_chunks=len(chunks), skipped=False)


def ingest_reports(
    pdf_paths: list[Path],
    settings: Settings,
    chunker: Chunker,
    embedder: Embedder,
    store: VectorStore,
    force: bool | None = None,
) -> list[IngestResult]:
    reports = check_reports(pdf_paths, settings)
    return [
        ingest_report(p, reports[source_name(p)], settings, chunker, embedder, store, force)
        for p in pdf_paths
    ]


def check_reports(pdf_paths: list[Path], settings: Settings) -> dict[str, ReportInfo]:
    """Every report has a reports.yaml entry. Cheap: run it before loading models or Docling."""
    if not pdf_paths:
        raise FileNotFoundError(
            f"No reports found. Put PDFs in {settings.paths.raw_dir} "
            f"(or cached Docling JSON in {settings.paths.processed_dir})."
        )
    path = settings.paths.reports
    reports = load_reports(path)
    if missing := [source_name(p) for p in pdf_paths if source_name(p) not in reports]:
        raise ValueError(
            f"No entry for {', '.join(missing)} in {path}. Add institution, title and date."
        )
    return reports
