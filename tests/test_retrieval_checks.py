import pytest

from sustaincheck.evaluation.retrieval_checks import known_answers, load_known_answers
from sustaincheck.schemas import Chunk, KnownAnswer

TEXTS = [
    "Total electricity consumption: 12,886.625",
    "Annual potable water use: 4,151,402,773",
    "Rating: Silver Score: 53.98",
]


@pytest.fixture
def filled(retriever, store, fake_embedder):
    chunks = [
        Chunk(id=f"r_chunk_{i}", text=t, source="r", chunk_index=i) for i, t in enumerate(TEXTS)
    ]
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


def test_load_known_answers_missing_file_is_empty(tmp_path):
    assert load_known_answers(tmp_path / "nope.yaml") == {}


def test_committed_questions_file_parses():
    from sustaincheck.config import Settings

    questions = load_known_answers(Settings(_env_file=None).paths.eval_questions)
    assert questions and all(items for items in questions.values())
