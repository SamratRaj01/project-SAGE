import pytest
from fastapi.testclient import TestClient

from sustaincheck.api.app import create_app
from sustaincheck.interfaces import LLMError
from sustaincheck.qa.answerer import NOT_FOUND
from sustaincheck.retrieval.retriever import Retriever
from sustaincheck.schemas import Answer, CheckResult, ExtractedClaims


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


DRAFT = "We earned a Gold rating."


class ScriptedCheck:
    """Lists one claim, then finds no source for it."""

    model = "scripted"

    def complete(self, *, system, user, schema):
        if schema is ExtractedClaims:
            claim = {"text": "SNHU earned a Gold rating", "quote": DRAFT, "type": "rating"}
            return schema.model_validate({"claims": [claim]})
        fields = dict.fromkeys(["passage", "quote", "reason", "rewrite"])
        return schema(numbers=[], explanation="", verdict="no_source_found", **fields)


class FailingLLM:
    model = "failing"

    def complete(self, *, system, user, schema):
        raise LLMError("usage limit reached")


@pytest.fixture
def post_check(retriever, store, fake_embedder, make_chunks):
    def post(text, llm, library=True):
        if library:
            chunks = make_chunks("a", ["a text"])
            store.replace_source(chunks, fake_embedder.embed_documents(["a text"]))
        with TestClient(create_app(retriever, llm)) as c:
            return c.post("/api/check", json={"text": text})

    return post


def test_check_returns_a_verdict_per_claim(post_check):
    res = post_check(DRAFT, ScriptedCheck())
    assert res.status_code == 200
    result = CheckResult.model_validate(res.json())
    assert [(c.quote, c.result.verdict) for c in result.claims] == [(DRAFT, "no_source_found")]


@pytest.mark.parametrize("text", ["", "  \n ", "word " * 5001, "x" * 100_001])
def test_check_refuses_a_bad_draft(post_check, text):
    # FailingLLM: a 422 also shows the LLM was never called
    assert post_check(text, FailingLLM()).status_code == 422


def test_check_passes_on_the_llm_error(post_check):
    res = post_check(DRAFT, FailingLLM())
    assert (res.status_code, res.json()["detail"]) == (502, "usage limit reached")


def test_check_refuses_an_empty_library(post_check):
    # otherwise every claim would come back as "no source found"
    res = post_check(DRAFT, ScriptedCheck(), library=False)
    assert res.status_code == 503 and "sustaincheck ingest" in res.json()["detail"]


def test_search_works_without_an_api_key_and_check_explains(client, monkeypatch):
    def no_key(settings):
        raise ValueError("No Gemini API key.")

    monkeypatch.setattr("sustaincheck.api.app.build_llm", no_key)
    assert client.post("/api/search", json={"query": "x"}).status_code == 200
    res = client.post("/api/check", json={"text": DRAFT})
    assert (res.status_code, res.json()["detail"]) == (503, "No Gemini API key.")


QUESTION = "What overall STARS score did SNHU get?"


class ScriptedAnswer:
    model = "scripted"

    def complete(self, *, system, user, schema):
        return schema(citations=[], answer="", found=False)


@pytest.fixture
def post_ask(retriever, store, fake_embedder, make_chunks):
    def post(question, llm, library=True):
        if library:
            chunks = make_chunks("a", ["a text"])
            store.replace_source(chunks, fake_embedder.embed_documents(["a text"]))
        with TestClient(create_app(retriever, llm)) as c:
            return c.post("/api/ask", json={"question": question})

    return post


def test_ask_returns_an_answer(post_ask):
    res = post_ask(QUESTION, ScriptedAnswer())
    assert res.status_code == 200
    answer = Answer.model_validate(res.json())
    assert (answer.found, answer.text, answer.question) == (False, NOT_FOUND, QUESTION)


@pytest.mark.parametrize("question", ["", "   ", "x" * 1001])
def test_ask_refuses_a_bad_question(post_ask, question):
    assert post_ask(question, FailingLLM()).status_code == 422


def test_ask_passes_on_the_llm_error(post_ask):
    res = post_ask(QUESTION, FailingLLM())
    assert (res.status_code, res.json()["detail"]) == (502, "usage limit reached")


def test_ask_refuses_an_empty_library(post_ask):
    res = post_ask(QUESTION, ScriptedAnswer(), library=False)
    assert res.status_code == 503 and "sustaincheck ingest" in res.json()["detail"]


def test_ask_explains_a_missing_api_key(client, monkeypatch):
    def no_key(settings):
        raise ValueError("No Gemini API key.")

    monkeypatch.setattr("sustaincheck.api.app.build_llm", no_key)
    res = client.post("/api/ask", json={"question": QUESTION})
    assert (res.status_code, res.json()["detail"]) == (503, "No Gemini API key.")
