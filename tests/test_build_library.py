import datetime as dt
from types import SimpleNamespace

import numpy as np
import pytest

from sustaincheck.config import Settings
from sustaincheck.ingestion.chunker import DocumentChunker
from sustaincheck.pipelines.build_library import ingest_report, ingest_reports
from sustaincheck.store.chroma_store import ChromaVectorStore


@pytest.fixture
def lib(tmp_path, sample_doc, report_info, word_tokenizer, fake_embedder):
    settings = Settings(
        _env_file=None,
        paths={
            "raw_dir": tmp_path / "raw",
            "processed_dir": tmp_path / "processed",
            "vector_db_dir": tmp_path / "db",
            "reports": tmp_path / "reports.yaml",
        },
    )
    settings.paths.processed_dir.mkdir(parents=True)
    # the cached Docling JSON stands in for the PDF, so no Docling run
    sample_doc.save_as_json(settings.paths.processed_dir / "R.json")
    settings.paths.reports.write_text(
        "R:\n  institution: Southern New Hampshire University\n  short_name: SNHU\n"
        "  title: STARS Report\n  date: 2026-02-26\n"
    )
    return SimpleNamespace(
        settings=settings,
        pdf=settings.paths.raw_dir / "R.pdf",
        doc=sample_doc,
        info=report_info.model_copy(update={"source": "R"}),
        chunker=DocumentChunker(word_tokenizer),
        embedder=fake_embedder,
        store=ChromaVectorStore(tmp_path / "db", collection="test"),
        facts=ChromaVectorStore(tmp_path / "db", collection="test_facts"),
    )


def _ingest(lib, info=None):
    return ingest_report(
        lib.pdf, info or lib.info, lib.settings, lib.chunker, lib.embedder, lib.store, lib.facts
    )


def test_ingest_embeds_header_and_stores_body(lib):
    result = _ingest(lib)
    _, docs, vecs = lib.store.get_embeddings("R")
    chunks = lib.chunker.build_chunks(lib.doc, lib.info)
    assert not result.skipped and docs == [c.text for c in chunks]
    assert np.allclose(vecs, lib.embedder.embed_documents([c.search_text() for c in chunks]))


def test_ingest_skips_when_unchanged(lib):
    _ingest(lib)
    assert _ingest(lib).skipped


def test_ingest_reembeds_when_report_date_changes(lib):
    _ingest(lib)
    later = lib.info.model_copy(update={"date": dt.date(2026, 2, 27)})  # same month in the header
    assert not _ingest(lib, later).skipped
    assert lib.store.get_records("R")["R_chunk_0"][1]["report_date"] == 20260227


def test_missing_entry_fails_before_parsing(lib, monkeypatch):
    monkeypatch.setattr(
        "sustaincheck.pipelines.build_library.load_document",
        lambda *a, **k: pytest.fail("parsed before checking entries"),
    )
    raw = lib.settings.paths.raw_dir
    with pytest.raises(ValueError, match=r"NEW_A.*NEW_B"):
        ingest_reports(
            [raw / "R.pdf", raw / "NEW_A.pdf", raw / "NEW_B.pdf"],
            lib.settings,
            lib.chunker,
            lib.embedder,
            lib.store,
            lib.facts,
        )


def test_ingest_stores_facts_apart_from_the_passages(lib):
    result = _ingest(lib)
    _, facts, vecs = lib.facts.get_embeddings("R")
    assert sorted(facts) == [
        "Total electricity consumption: 12,886.625",
        "Total stationary fuel consumption: 14,365.72",
    ]
    assert result.num_facts == 2 and lib.store.count() == result.num_chunks


def test_missing_facts_are_added_without_reembedding_passages(lib, monkeypatch):
    _ingest(lib)
    lib.facts.delete_source("R")
    monkeypatch.setattr(lib.store, "replace_source", lambda *a: pytest.fail("re-embedded"))
    assert not _ingest(lib).skipped and lib.facts.count() == 2


def test_old_facts_are_removed_when_a_report_has_none(lib, monkeypatch):
    _ingest(lib)
    monkeypatch.setattr("sustaincheck.pipelines.build_library.build_facts", lambda chunks: [])
    assert _ingest(lib).num_facts == 0 and lib.facts.count() == 0
    assert _ingest(lib).skipped
