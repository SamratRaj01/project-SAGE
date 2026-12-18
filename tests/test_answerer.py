import datetime as dt

import pytest

from sustaincheck.config import InstitutionConfig
from sustaincheck.qa.answerer import NOT_FOUND, WITHHELD, ReportAnswerer
from sustaincheck.schemas import SearchResult

ELECTRICITY = "Total electricity consumption:\n12,886.625"
HOUSING = "Percentage of students living in campus housing:\n0.56"


def _passage(i, text):
    return SearchResult(
        id=f"R_chunk_{i}",
        text=text,
        source="R",
        chunk_index=i,
        score=0.5,
        header="SNHU | STARS Report | February 2026",
        report_title="STARS Report",
        report_date=dt.date(2026, 2, 26),
        pages=[i],
    )


PASSAGES = [
    _passage(0, "Nothing useful here."),
    _passage(1, f"Energy.\n{ELECTRICITY}\nPoints: 2.1"),
    _passage(2, f"Housing.\n{HOUSING}"),
]


class StubRetriever:
    def __init__(self, passages=PASSAGES):
        self.passages, self.queries = passages, []

    def search(self, query, k=None, source=None):
        self.queries.append(query)
        return self.passages


class ScriptedLLM:
    model = "scripted"

    def __init__(self, *answers):
        self.answers, self.prompts = list(answers), []

    def complete(self, *, system, user, schema):
        self.prompts.append(user)
        return schema.model_validate(self.answers.pop(0))


def _draft(answer="SNHU used about 12,900 MWh of electricity.", *citations, found=True):
    if not citations and found:
        citations = (("p2", "Total electricity consumption: 12,886.625"),)
    return {
        "citations": [{"passage": p, "quote": q} for p, q in citations],
        "answer": answer,
        "found": found,
    }


def _ask(*answers, question="How much electricity did SNHU use?", retriever=None):
    llm = ScriptedLLM(*answers)
    answerer = ReportAnswerer(llm, retriever or StubRetriever(), InstitutionConfig(), 0.01)
    return answerer.answer(question), llm


def test_answers_with_the_cited_quote():
    answer, llm = _ask(_draft())
    assert answer.found and answer.text == "SNHU used about 12,900 MWh of electricity."
    assert [(e.chunk_id, e.quote, e.pages) for e in answer.evidence] == [
        ("R_chunk_1", ELECTRICITY, [1])
    ]
    assert (answer.model, answer.question) == ("scripted", "How much electricity did SNHU use?")
    assert len(llm.prompts) == 1


def test_cites_several_passages():
    answer, _ = _ask(
        _draft(
            "SNHU used about 12,900 MWh, and 0.56% of students live on campus.",
            ("p3", HOUSING),
            ("p2", ELECTRICITY),
        )
    )
    assert [e.chunk_id for e in answer.evidence] == ["R_chunk_2", "R_chunk_1"]


def test_same_quote_cited_twice_is_one_evidence():
    answer, _ = _ask(_draft("About 12,900 MWh.", ("p2", ELECTRICITY), ("p2", ELECTRICITY)))
    assert len(answer.evidence) == 1


def test_quote_not_in_passage_is_retried_then_accepted():
    answer, llm = _ask(_draft("About 12,900 MWh.", ("p2", "Electricity used: 12,886")), _draft())
    assert answer.found
    assert len(llm.prompts) == 2
    assert "Your last answer was rejected" in llm.prompts[1]


def test_unknown_passage_id_is_rejected():
    bad = _draft("About 12,900 MWh.", ("p9", ELECTRICITY))
    answer, llm = _ask(bad, bad)
    assert (answer.found, answer.text, answer.evidence) == (False, WITHHELD, [])
    assert len(llm.prompts) == 2


def test_number_not_in_any_quote_is_withheld():
    bad = _draft("SNHU used about 15,000 MWh.")
    answer, llm = _ask(bad, bad)
    assert answer.text == WITHHELD
    assert "15,000" in llm.prompts[1]


def test_percent_field_read_as_percent():
    answer, llm = _ask(_draft("0.56% of students live on campus.", ("p3", f"{HOUSING}%")))
    assert answer.found and answer.evidence[0].quote == HOUSING
    assert "0.56%" in llm.prompts[0]


def test_energy_in_kwh_is_rejected():
    bad = _draft("SNHU used 12,886.625 kWh.")
    answer, _ = _ask(bad, bad)
    assert answer.text == WITHHELD


def test_number_from_the_question_is_allowed():
    answer, _ = _ask(
        _draft("No, about 12,900 MWh, not 20,000."),
        question="Did SNHU use 20,000 MWh of electricity?",
    )
    assert answer.found


def test_report_year_is_allowed():
    answer, _ = _ask(_draft("In 2026 the report gives about 12,900 MWh."))
    assert answer.found


def test_other_year_is_rejected():
    bad = _draft("In 2019 SNHU used about 12,900 MWh.")
    answer, _ = _ask(bad, bad)
    assert answer.text == WITHHELD


def test_found_without_citations_is_rejected():
    bad = {"citations": [], "answer": "About 12,900 MWh.", "found": True}
    answer, llm = _ask(bad, bad)
    assert answer.text == WITHHELD and len(llm.prompts) == 2


def test_not_found_ignores_citations():
    answer, llm = _ask(_draft("No idea.", ("p2", ELECTRICITY), found=False))
    assert (answer.found, answer.text, answer.evidence) == (False, NOT_FOUND, [])
    assert len(llm.prompts) == 1


def test_empty_library_raises():
    with pytest.raises(ValueError, match="sustaincheck ingest"):
        _ask(retriever=StubRetriever([]))


def test_blank_question_raises():
    retriever = StubRetriever()
    with pytest.raises(ValueError):
        _ask(question="  \n", retriever=retriever)
    assert retriever.queries == []


def test_question_is_wrapped_as_data():
    _, llm = _ask(_draft())
    assert "<question-" in llm.prompts[0]
    assert "How much electricity did SNHU use?" in llm.prompts[0]
    assert "[p2] SNHU | STARS Report | February 2026" in llm.prompts[0]


def test_number_from_the_question_alone_is_not_confirmed():
    bad = _draft("Yes, SNHU used 20,000 MWh.")
    answer, _ = _ask(bad, bad, question="Did SNHU use 20,000 MWh of electricity?")
    assert answer.text == WITHHELD


@pytest.mark.parametrize(
    "text", ["SNHU used under 100,000 MWh.", "SNHU used more than 2 MWh of electricity."]
)
def test_a_bound_far_from_the_report_is_rejected(text):
    bad = _draft(text)
    answer, _ = _ask(bad, bad)
    assert answer.text == WITHHELD


def test_a_bound_close_to_the_report_is_accepted():
    answer, _ = _ask(_draft("SNHU used more than 12,000 MWh of electricity."))
    assert answer.found
