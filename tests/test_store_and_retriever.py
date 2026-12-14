import pytest

from sustaincheck.retrieval.retriever import Retriever
from sustaincheck.schemas import SearchResult


@pytest.fixture
def chunks_for(make_chunks):
    return lambda source, n: make_chunks(source, [f"{source} text {i}" for i in range(n)])


def test_replace_source_stores_and_replaces(store, fake_embedder, chunks_for):
    first = chunks_for("a", 5)
    store.replace_source(first, fake_embedder.embed_documents([c.text for c in first]))
    assert store.count() == 5

    second = chunks_for("a", 2)
    store.replace_source(second, fake_embedder.embed_documents([c.text for c in second]))
    assert sorted(store.get_ids("a")) == ["a_chunk_0", "a_chunk_1"]


def test_replace_source_leaves_other_sources_alone(store, fake_embedder, chunks_for):
    for src in ("a", "b"):
        cs = chunks_for(src, 3)
        store.replace_source(cs, fake_embedder.embed_documents([c.text for c in cs]))
    assert store.list_sources() == ["a", "b"]
    assert store.count() == 6


def test_replace_source_rejects_mixed_sources(store, fake_embedder, chunks_for):
    mixed = chunks_for("a", 1) + chunks_for("b", 1)
    with pytest.raises(ValueError):
        store.replace_source(mixed, fake_embedder.embed_documents([c.text for c in mixed]))


def test_exact_text_is_top_hit(retriever, store, fake_embedder, chunks_for):
    chunks = chunks_for("r", 20)
    store.replace_source(chunks, fake_embedder.embed_documents([c.text for c in chunks]))

    target = chunks[3]
    results = retriever.search(target.text)
    assert results[0].id == target.id
    assert results[0].score == pytest.approx(1.0, abs=1e-4)
    assert len(results) == 3
    assert results[0].score >= results[1].score >= results[2].score


def test_search_filters_by_source(retriever, store, fake_embedder, chunks_for):
    for src in ("a", "b"):
        cs = chunks_for(src, 3)
        store.replace_source(cs, fake_embedder.embed_documents([c.text for c in cs]))
    results = retriever.search("a text 0", k=5, source="b")
    assert {r.source for r in results} == {"b"}


def test_empty_query_rejected(retriever):
    with pytest.raises(ValueError):
        retriever.search("   ")


def test_query_returns_header(store, fake_embedder, make_chunks):
    chunks = make_chunks("r", ["alpha", "beta"])
    store.replace_source(chunks, fake_embedder.embed_documents([c.text for c in chunks]))
    res = store.query(fake_embedder.embed_query("alpha"), k=1)
    assert res[0].header == chunks[0].header.render() and res[0].rerank_score is None


def test_get_records_roundtrip(store, fake_embedder, make_chunks):
    chunks = make_chunks("r", ["alpha"])
    store.replace_source(chunks, fake_embedder.embed_documents(["alpha"]))
    assert store.get_records("r") == {"r_chunk_0": ("alpha", chunks[0].metadata())}


def _fill(store, fake_embedder, make_chunks, texts):
    chunks = make_chunks("r", texts)
    store.replace_source(chunks, fake_embedder.embed_documents([c.text for c in chunks]))
    return chunks


def test_rerank_reorders_and_keeps_cosine(store, fake_embedder, fake_reranker, make_chunks):
    _fill(store, fake_embedder, make_chunks, ["short", "a much longer chunk of text"])
    results = Retriever(fake_embedder, store, top_k=2, reranker=fake_reranker).search("short")
    assert [x.id for x in results] == ["r_chunk_1", "r_chunk_0"]
    assert results[1].score == pytest.approx(1.0, abs=1e-4)  # exact match keeps its cosine
    assert results[0].rerank_score > results[1].rerank_score


def test_reranker_sees_header_and_body(store, fake_embedder, fake_reranker, make_chunks):
    chunks = _fill(store, fake_embedder, make_chunks, ["alpha"])
    Retriever(fake_embedder, store, reranker=fake_reranker).search("alpha")
    assert fake_reranker.seen[0] == [chunks[0].search_text()]


def test_k_larger_than_candidates(store, fake_embedder, fake_reranker, make_chunks):
    _fill(store, fake_embedder, make_chunks, [f"text {i}" for i in range(6)])
    r = Retriever(fake_embedder, store, reranker=fake_reranker, candidates=2)
    assert len(r.search("text 0", k=4)) == 4


def test_fewer_chunks_than_candidates(store, fake_embedder, fake_reranker, make_chunks):
    _fill(store, fake_embedder, make_chunks, ["a", "b", "c"])
    r = Retriever(fake_embedder, store, reranker=fake_reranker, candidates=20)
    assert len(r.search("a", k=5)) == 3


def test_old_index_without_header_reranks_body(fake_embedder, fake_reranker):
    class StubStore:
        def query(self, embedding, k=5, source=None):
            return [SearchResult(id="x_chunk_0", text="body", source="x", chunk_index=0, score=0.5)]

    results = Retriever(fake_embedder, StubStore(), reranker=fake_reranker).search("q")
    assert fake_reranker.seen[0] == ["body"] and results[0].rerank_score is not None


def test_no_reranker_leaves_rerank_score_empty(retriever, store, fake_embedder, make_chunks):
    _fill(store, fake_embedder, make_chunks, ["a", "b"])
    assert all(r.rerank_score is None for r in retriever.search("a"))


def test_retriever_does_not_import_the_cross_encoder():
    import subprocess
    import sys

    code = (
        "import sys, sustaincheck.retrieval.retriever; "
        "sys.exit('sustaincheck.reranking.cross_encoder' in sys.modules)"
    )
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


def test_vector_search_skips_the_reranker(store, fake_embedder, fake_reranker, make_chunks):
    _fill(store, fake_embedder, make_chunks, ["short", "a much longer chunk of text"])
    r = Retriever(fake_embedder, store, reranker=fake_reranker)
    hits = r.vector_search("short", k=2)
    assert hits[0].id == "r_chunk_0" and all(h.rerank_score is None for h in hits)
    assert fake_reranker.seen == []


def test_search_results_carry_the_report_details(store, make_chunks, fake_embedder):
    (chunk,) = make_chunks("r", ["alpha"])
    chunk.header.pages = [3, 4, 5]
    store.replace_source([chunk], fake_embedder.embed_documents([chunk.search_text()]))
    (hit,) = store.query(fake_embedder.embed_query("alpha"))
    assert hit.report_title == "STARS Report" and hit.report_date.isoformat() == "2026-02-26"
    assert hit.pages == [3, 4, 5]
