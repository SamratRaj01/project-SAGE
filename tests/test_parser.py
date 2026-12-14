import hashlib
import sys
from types import SimpleNamespace

import pytest
from docling_core.types.doc import DoclingDocument
from docling_core.types.doc.document import DocumentOrigin

from sustaincheck.ingestion.parser import load_document


def _doc(pdf_bytes: bytes) -> DoclingDocument:
    # binary_hash as Docling writes it: the low 64 bits of the PDF's SHA-256
    digest = int(hashlib.sha256(pdf_bytes).hexdigest(), 16) & 0xFFFFFFFFFFFFFFFF
    origin = DocumentOrigin(mimetype="application/pdf", binary_hash=digest, filename="R.pdf")
    return DoclingDocument(name=pdf_bytes.decode(), origin=origin)


@pytest.fixture
def report(tmp_path, monkeypatch):
    """R.pdf with its cached JSON. The fake converter names each document after the PDF's bytes."""
    pdf, cache = tmp_path / "R.pdf", tmp_path / "R.json"
    pdf.write_bytes(b"v1")
    _doc(b"v1").save_as_json(cache)
    converted: list[bytes] = []

    class FakeConverter:
        def convert(self, path: str):
            converted.append(pdf.read_bytes())
            return SimpleNamespace(
                status=SimpleNamespace(name="SUCCESS"), document=_doc(converted[-1])
            )

    monkeypatch.setitem(
        sys.modules,
        "docling.document_converter",
        SimpleNamespace(DocumentConverter=FakeConverter),
    )
    return SimpleNamespace(pdf=pdf, cache=cache, converted=converted)


def test_unchanged_pdf_uses_cache(report):
    assert load_document(report.pdf, report.cache).name == "v1"
    assert report.converted == []


def test_replaced_pdf_is_reparsed_once(report):
    report.pdf.write_bytes(b"v2")
    assert load_document(report.pdf, report.cache).name == "v2"
    assert load_document(report.pdf, report.cache).name == "v2"  # the cache was refreshed
    assert report.converted == [b"v2"]


def test_cache_works_without_the_pdf(report):
    report.pdf.unlink()
    assert load_document(report.pdf, report.cache).name == "v1"
    assert report.converted == []


def test_cache_without_a_recorded_hash_is_reused(report):
    DoclingDocument(name="no origin").save_as_json(report.cache)
    assert load_document(report.pdf, report.cache).name == "no origin"
    assert report.converted == []
