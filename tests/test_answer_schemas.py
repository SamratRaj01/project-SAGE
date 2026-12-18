import datetime as dt

import pytest
from pydantic import ValidationError

from sustaincheck.schemas import Answer, AskRequest, Evidence

EVIDENCE = Evidence(
    chunk_id="R_chunk_1",
    source="R",
    report_title="STARS Report",
    report_date=dt.date(2026, 2, 26),
    quote="Total: 12,886.625",
    passage="Intro.\nTotal: 12,886.625",
)


def _answer(found, evidence):
    return Answer(
        question="q",
        model="m",
        answered_at=dt.datetime(2026, 12, 17, tzinfo=dt.UTC),
        found=found,
        text="t",
        evidence=evidence,
    )


@pytest.mark.parametrize(("found", "evidence"), [(True, []), (False, [EVIDENCE])])
def test_answer_found_exactly_when_it_has_evidence(found, evidence):
    with pytest.raises(ValidationError):
        _answer(found, evidence)


@pytest.mark.parametrize(("found", "evidence"), [(True, [EVIDENCE]), (False, [])])
def test_consistent_answer_validates(found, evidence):
    assert _answer(found, evidence).schema_version == "1.0"


@pytest.mark.parametrize("question", ["", "   \n", "x" * 1001])
def test_ask_request_rejects_a_bad_question(question):
    with pytest.raises(ValidationError):
        AskRequest(question=question)


def test_ask_request_accepts_a_question():
    assert AskRequest(question="What is the STARS score?").question == "What is the STARS score?"
