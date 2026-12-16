import pytest

from sustaincheck.evaluation.retrieval_checks import (
    known_answers,
    known_answers_by_kind,
    load_known_answers,
    relevance_gap,
    sanity_check,
    search_speed,
    self_retrieval,
)
from sustaincheck.retrieval.retriever import Retriever
from sustaincheck.schemas import KnownAnswer

TEXTS = [
    "Total electricity consumption: 12,886.625",
    "Annual potable water use: 4,151,402,773",
    "Rating: Silver Score: 53.98",
]


@pytest.fixture
def filled(retriever, store, fake_embedder, make_chunks):
    chunks = make_chunks("r", TEXTS)
    store.replace_source(chunks, fake_embedder.embed_documents(TEXTS))
    return retriever


def test_known_answers_scores_hits_and_misses(filled):
    items = [
        KnownAnswer(question=TEXTS[0], answer="12,886.625"),
        KnownAnswer(question=TEXTS[2], answer="53.98"),
        KnownAnswer(question=TEXTS[1], answer="not in the report"),
    ]
    report = known_answers(filled, "r", items, k=3)
    assert report.total == 3
    assert report.hit_at[1] == pytest.approx(2 / 3)
    assert report.mrr == pytest.approx(2 / 3)
    assert [m.answer for m in report.misses] == ["not in the report"]


def test_load_known_answers(tmp_path):
    path = tmp_path / "q.yaml"
    path.write_text('r:\n  - question: Score?\n    answer: "53.98"\n')
    assert load_known_answers(path) == {"r": [KnownAnswer(question="Score?", answer="53.98")]}


def test_load_known_answers_reads_kind(tmp_path):
    path = tmp_path / "q.yaml"
    path.write_text(
        'r:\n  - question: Score?\n    answer: "53.98"\n    kind: claim\n'
        '  - question: Date?\n    answer: "Feb"\n'
    )
    items = load_known_answers(path)["r"]
    assert [i.kind for i in items] == ["claim", "report"]


def test_known_answers_by_kind_groups(filled):
    items = [
        KnownAnswer(question=TEXTS[0], answer="12,886.625"),
        KnownAnswer(question=TEXTS[2], answer="53.98", kind="claim"),
        KnownAnswer(question=TEXTS[1], answer="not in the report", kind="claim"),
    ]
    reports = known_answers_by_kind(filled, "r", items, k=3)
    assert list(reports) == ["all", "report", "claim"]
    assert reports["all"].total == 3 and reports["claim"].total == 2
    assert reports["claim"].hit_at[1] == pytest.approx(1 / 2)


def test_load_known_answers_missing_file_is_empty(tmp_path):
    assert load_known_answers(tmp_path / "nope.yaml") == {}


def test_committed_questions_file_parses():
    from sustaincheck.config import Settings

    questions = load_known_answers(Settings(_env_file=None).paths.eval_questions)
    assert questions and all(items for items in questions.values())
    stars = questions["SNHU_STARS_2026"]
    assert len(stars) == 139
    assert {qa.kind for qa in stars} == {"report", "everyday", "claim", "short", "sloppy", "text"}


def test_relevance_gap_uses_best_cosine_with_reranker(filled, store, fake_embedder, fake_reranker):
    reranked = Retriever(fake_embedder, store, reranker=fake_reranker)  # prefers the longest text
    g = relevance_gap(reranked, "r", relevant_query=TEXTS[2], unrelated_query="unrelated")
    assert g.relevant_score == pytest.approx(1.0, abs=1e-4)


def test_sanity_check_on_empty_source_is_a_runtime_error(retriever):
    with pytest.raises(RuntimeError, match="No vectors"):
        sanity_check(retriever, "missing")


def test_self_retrieval_probe_length(filled, monkeypatch):
    probes = []
    search = filled.search
    monkeypatch.setattr(filled, "search", lambda q, **kw: probes.append(q) or search(q, **kw))
    assert self_retrieval(filled, "r", words=2).sample_size == 3
    assert all(len(p.split()) == 2 for p in probes)


def test_search_speed_reports_seconds(filled):
    speed = search_speed(filled, TEXTS)
    assert 0 < speed.median <= speed.p95
