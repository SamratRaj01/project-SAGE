import datetime as dt

from sustaincheck.evaluation.answer_checks import (
    load_unanswerable,
    score_known,
    score_unanswerable,
)
from sustaincheck.schemas import Answer, Evidence, KnownAnswer


def _answer(text, *quotes):
    evidence = [
        Evidence(
            chunk_id="R_chunk_1",
            source="R",
            report_title="T",
            report_date=dt.date(2026, 2, 26),
            quote=q,
            passage=q,
        )
        for q in quotes
    ]
    return Answer(
        question="q",
        model="m",
        answered_at=dt.datetime(2026, 12, 17, tzinfo=dt.UTC),
        found=bool(evidence),
        text=text,
        evidence=evidence,
    )


KNOWN = KnownAnswer(question="Electricity?", answer="12,886.625")


def test_cited_when_the_value_is_in_a_quote_across_a_line_break():
    s = score_known("report", [(KNOWN, _answer("About 12,900 MWh.", "Total:\n12,886.625"))])
    assert (s.kind, s.total, s.answered, s.cited, s.misses) == ("report", 1, 1, 1, [])


def test_not_cited_when_the_value_is_only_in_the_text():
    answer = _answer("Exactly 12,886.625 MWh.", "Total: 27,252.345")
    s = score_known("report", [(KNOWN, answer)])
    assert (s.answered, s.cited) == (1, 0)
    assert s.misses == [("Electricity?", answer)]


def test_not_found_is_neither_answered_nor_cited():
    s = score_known("report", [(KNOWN, _answer("The reports don't say."))])
    assert (s.answered, s.cited, len(s.misses)) == (0, 0, 1)


def test_unanswerable_counts_a_found_answer_as_wrongly_answered():
    wrong = _answer("About 12,900 MWh.", "Total: 12,886.625")
    s = score_unanswerable([("Trees?", _answer("The reports don't say.")), ("Parking?", wrong)])
    assert (s.kind, s.total, s.answered, s.cited) == ("unanswerable", 2, 1, 0)
    assert s.misses == [("Parking?", wrong)]


def test_load_unanswerable(tmp_path):
    assert load_unanswerable(tmp_path / "missing.yaml") == {}
    path = tmp_path / "u.yaml"
    path.write_text("R:\n  - How many trees are on campus?\n")
    assert load_unanswerable(path) == {"R": ["How many trees are on campus?"]}
