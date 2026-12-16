from __future__ import annotations

import logging
from collections.abc import Sequence
from pathlib import Path

from sustaincheck.config import Settings
from sustaincheck.ingestion.facts import build_facts
from sustaincheck.ingestion.parser import cache_path_for, load_document
from sustaincheck.ingestion.reports import load_reports
from sustaincheck.interfaces import Chunker, Embedder, VectorStore
from sustaincheck.schemas import Chunk, IngestResult, ReportInfo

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
    facts_store: VectorStore,
    force: bool | None = None,
) -> IngestResult:
    force = settings.ingestion.force_rebuild if force is None else force
    source = report.source
    logger.info("Ingesting %s", source)

    doc = load_document(pdf_path, cache_path_for(pdf_path, settings.paths.processed_dir), force)
    chunks = chunker.build_chunks(doc, report)
    logger.info("%d chunks", len(chunks))

    facts = build_facts(chunks)
    # checked apart, so a change to the fact rules doesn't re-embed every passage
    new_chunks = _sync(source, chunks, embedder, store, force)
    new_facts = _sync(source, facts, embedder, facts_store, force)
    return IngestResult(
        source=source,
        num_chunks=len(chunks),
        num_facts=len(facts),
        skipped=not (new_chunks or new_facts),
    )


def _sync(
    source: str, entries: Sequence[Chunk], embedder: Embedder, store: VectorStore, force: bool
) -> bool:
    """Embeds and stores the entries unless the store already has exactly these."""
    # metadata too, not just ids: an edited reports.yaml or chunking change must re-embed
    fresh = {c.id: (c.text, c.metadata()) for c in entries}
    if not force and store.get_records(source) == fresh:
        logger.info("%s already embedded (%d entries), skipping", source, len(entries))
        return False
    if not entries:
        store.delete_source(source)
        return True
    embeddings = embedder.embed_documents([c.search_text() for c in entries], show_progress=True)
    store.replace_source(entries, embeddings)
    return True


def ingest_reports(
    pdf_paths: list[Path],
    settings: Settings,
    chunker: Chunker,
    embedder: Embedder,
    store: VectorStore,
    facts_store: VectorStore,
    force: bool | None = None,
) -> list[IngestResult]:
    reports = check_reports(pdf_paths, settings)
    return [
        ingest_report(
            p, reports[source_name(p)], settings, chunker, embedder, store, facts_store, force
        )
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
