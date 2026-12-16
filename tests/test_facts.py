import numpy as np
import pytest

from sustaincheck.ingestion.facts import build_facts, find_facts
from sustaincheck.retrieval.retriever import Retriever
from sustaincheck.store.chroma_store import ChromaVectorStore


def test_label_and_value_on_separate_lines():
    assert find_facts("Total electricity consumption:\n12,886.625\n\nCampus:\n- 0.56") == [
        "Total electricity consumption: 12,886.625",
        "Campus: 0.56",
    ]


def test_label_and_value_on_one_line():
    assert find_facts("Full-time equivalent of employees: 4,878.0") == [
        "Full-time equivalent of employees: 4,878.0"
    ]


def test_a_label_followed_by_another_label_does_not_swallow_it():
    text = "Calculates the following 6 figures:\n\nTotal energy in 2025:\n27,252.345"
    assert find_facts(text) == ["Total energy in 2025: 27,252.345"]


def test_values_without_a_number_are_not_facts():
    assert find_facts("Climate zone:\nCool\n\nNotes:\n---\n\nLast:") == []


def test_long_text_after_a_label_is_not_a_value():
    assert find_facts("Narrative:\n" + "In 2025 we planted trees. " * 10) == []


def test_links_are_not_facts():
    assert find_facts("Website URL:\nhttps://snhu.edu/2025\n\nCopy:\n[2025.csv](/a/2025.csv)") == []


def test_intro_before_the_label_is_dropped():
    text = "The tool calculates the following figure: Points earned:\n0.5"
    assert find_facts(text) == ["Points earned: 0.5"]


def test_build_facts_points_at_the_passage_and_keeps_repeats_once(make_chunks):
    chunks = make_chunks("r", ["no facts", "Staff:\n10", "Staff:\n10\n\nWater:\n5"])
    facts = build_facts(chunks)
    assert [(f.id, f.text, f.chunk_index) for f in facts] == [
        ("r_chunk_1_fact_0", "Staff: 10", 1),
        ("r_chunk_2_fact_1", "Water: 5", 2),
    ]
    assert facts[0].header == chunks[1].header


class KeywordReranker:
    def score(self, query: str, texts: list[str]) -> np.ndarray:
        return np.array([1.0 if t.startswith(query) else 0.1 for t in texts])


@pytest.fixture
def searcher(tmp_path, store, fake_embedder, make_chunks):
    chunks = make_chunks("r", ["intro", "Notes\n\nStaff:\n10", "other"])
    facts = ChromaVectorStore(tmp_path / "db", collection="test_facts")
    for s, entries in ((store, chunks), (facts, build_facts(chunks))):
        s.replace_source(entries, fake_embedder.embed_documents([c.search_text() for c in entries]))
    return lambda **kw: Retriever(fake_embedder, store, reranker=KeywordReranker(), **kw), facts


def test_a_fact_lifts_its_passage(searcher):
    build, facts = searcher
    top = build(facts=facts).search("Staff")[0]
    assert top.id == "r_chunk_1" and top.rerank_score == 1.0
    assert top.text == "Notes\n\nStaff:\n10"  # the passage, not the fact
    assert all(r.rerank_score == 0.1 for r in build().search("Staff"))


def test_a_passage_found_only_through_a_fact(searcher):
    build, facts = searcher
    r = build(facts=facts, candidates=1, top_k=1)
    cosine = {h.id: h.score for h in r.vector_search("Staff", k=3)}
    assert next(iter(cosine)) != "r_chunk_1"  # not the one vector candidate
    (hit,) = r.search("Staff")
    assert hit.id == "r_chunk_1" and hit.score == pytest.approx(cosine[hit.id], abs=1e-5)


def test_each_passage_is_returned_once(searcher):
    build, facts = searcher
    ids = [r.id for r in build(facts=facts).search("Staff", k=3)]
    assert len(set(ids)) == len(ids) == 3


def test_facts_respect_the_source_filter(searcher):
    build, facts = searcher
    assert build(facts=facts).search("Staff", source="other") == []
