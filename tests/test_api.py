import pytest
from fastapi.testclient import TestClient

from sustaincheck.api.app import create_app
from sustaincheck.retrieval.retriever import Retriever


@pytest.fixture
def client(retriever, store, fake_embedder, make_chunks):
    for src in ("a", "b"):
        chunks = make_chunks(src, [f"{src} text {i}" for i in range(3)])
        store.replace_source(chunks, fake_embedder.embed_documents([c.text for c in chunks]))
    with TestClient(create_app(retriever)) as c:
        yield c


def test_health_reports_library(client):
    assert client.get("/api/health").json() == {"status": "ok", "chunks": 6, "sources": ["a", "b"]}


def test_search_returns_exact_text_first(client):
    hits = client.post("/api/search", json={"query": "b text 1", "k": 2}).json()
    assert len(hits) == 2
    assert hits[0]["id"] == "b_chunk_1"
    assert all(h["rerank_score"] is None for h in hits)


def test_search_filters_by_source(client):
    hits = client.post("/api/search", json={"query": "b text 1", "source": "a"}).json()
    assert {h["source"] for h in hits} == {"a"}


@pytest.mark.parametrize("body", [{"query": ""}, {"query": "   "}, {"query": "x", "k": 0}])
def test_search_rejects_bad_input(client, body):
    assert client.post("/api/search", json=body).status_code == 422


def test_old_paths_are_gone(client):
    assert client.post("/search", json={"query": "x"}).status_code == 404


def test_search_returns_rerank_fields(store, fake_embedder, fake_reranker, make_chunks):
    chunks = make_chunks("a", ["a text 0", "a text 1"])
    store.replace_source(chunks, fake_embedder.embed_documents([c.text for c in chunks]))
    app = create_app(Retriever(fake_embedder, store, top_k=2, reranker=fake_reranker))
    with TestClient(app) as c:
        body = c.post("/api/search", json={"query": "a text 0"}).json()
    assert body[0]["rerank_score"] is not None and body[0]["header"].startswith("Southern")
