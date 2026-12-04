import pytest
from fastapi.testclient import TestClient

from sustaincheck.api.app import create_app
from sustaincheck.schemas import Chunk


@pytest.fixture
def client(retriever, store, fake_embedder):
    for src in ("a", "b"):
        chunks = [
            Chunk(id=f"{src}_chunk_{i}", text=f"{src} text {i}", source=src, chunk_index=i)
            for i in range(3)
        ]
        store.replace_source(chunks, fake_embedder.embed_documents([c.text for c in chunks]))
    with TestClient(create_app(retriever)) as c:
        yield c


def test_health_reports_library(client):
    assert client.get("/api/health").json() == {"status": "ok", "chunks": 6, "sources": ["a", "b"]}


def test_search_returns_exact_text_first(client):
    hits = client.post("/api/search", json={"query": "b text 1", "k": 2}).json()
    assert len(hits) == 2
    assert hits[0]["id"] == "b_chunk_1"


def test_search_filters_by_source(client):
    hits = client.post("/api/search", json={"query": "b text 1", "source": "a"}).json()
    assert {h["source"] for h in hits} == {"a"}


@pytest.mark.parametrize("body", [{"query": ""}, {"query": "   "}, {"query": "x", "k": 0}])
def test_search_rejects_bad_input(client, body):
    assert client.post("/api/search", json=body).status_code == 422


def test_old_paths_are_gone(client):
    assert client.post("/search", json={"query": "x"}).status_code == 404
