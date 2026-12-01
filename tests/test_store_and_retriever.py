import pytest

from sustaincheck.ingestion.chunker import build_chunks
from sustaincheck.schemas import Chunk


def _chunks(source: str, n: int) -> list[Chunk]:
    return [
        Chunk(id=f"{source}_chunk_{i}", text=f"{source} text {i}", source=source, chunk_index=i)
        for i in range(n)
    ]


def test_replace_source_stores_and_replaces(store, fake_embedder):
    first = _chunks("a", 5)
    store.replace_source(first, fake_embedder.embed_documents([c.text for c in first]))
    assert store.count() == 5

    second = _chunks("a", 2)
    store.replace_source(second, fake_embedder.embed_documents([c.text for c in second]))
    assert sorted(store.get_ids("a")) == ["a_chunk_0", "a_chunk_1"]


def test_replace_source_leaves_other_sources_alone(store, fake_embedder):
    for src in ("a", "b"):
        cs = _chunks(src, 3)
        store.replace_source(cs, fake_embedder.embed_documents([c.text for c in cs]))
    assert store.list_sources() == ["a", "b"]
    assert store.count() == 6


def test_replace_source_rejects_mixed_sources(store, fake_embedder):
    mixed = _chunks("a", 1) + _chunks("b", 1)
    with pytest.raises(ValueError):
        store.replace_source(mixed, fake_embedder.embed_documents([c.text for c in mixed]))


def test_exact_text_is_top_hit(retriever, store, fake_embedder):
    chunks = build_chunks(" ".join(f"w{i}" for i in range(1000)), "r", max_tokens=50, overlap=5)
    store.replace_source(chunks, fake_embedder.embed_documents([c.text for c in chunks]))

    target = chunks[3]
    results = retriever.search(target.text)
    assert results[0].id == target.id
    assert results[0].score == pytest.approx(1.0, abs=1e-4)
    assert len(results) == 3
    assert results[0].score >= results[1].score >= results[2].score


def test_search_filters_by_source(retriever, store, fake_embedder):
    for src in ("a", "b"):
        cs = _chunks(src, 3)
        store.replace_source(cs, fake_embedder.embed_documents([c.text for c in cs]))
    results = retriever.search("a text 0", k=5, source="b")
    assert {r.source for r in results} == {"b"}


def test_empty_query_rejected(retriever):
    with pytest.raises(ValueError):
        retriever.search("   ")
