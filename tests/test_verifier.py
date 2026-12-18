import datetime as dt

import pytest

from sustaincheck.config import InstitutionConfig
from sustaincheck.schemas import Claim, SearchResult
from sustaincheck.verification.verifier import ClaimVerifier

QUOTE = "Percentage of departments with sustainability course offerings: 82.75862068965517"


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
        pages=[19],
    )


PASSAGES = [
    _passage(0, "Nothing useful here."),
    _passage(1, f"Intro.\n{QUOTE.replace(': ', ':' + chr(10))}\nPoints: 6.6"),
]


class StubRetriever:
    def __init__(self, passages=PASSAGES):
        self.passages, self.queries = passages, []

    def search(self, query, k=None, source=None):
        self.queries.append(query)
        return self.passages


class VerdictLLM:
    model = "scripted"

    def __init__(self, *answers):
        self.answers, self.prompts = list(answers), []

    def complete(self, *, system, user, schema):
        self.prompts.append(user)
        return schema.model_validate(self.answers.pop(0))


def _claim(text="83% of SNHU departments offer sustainability courses"):
    return Claim(id="c1", text=text, quote=text, start=0, end=len(text), type="number")


def _answer(**changes):
    base = {
        "explanation": "e",
        "passage": "p2",
        "quote": QUOTE,
        "numbers": [{"claim": "83%", "report": "82.75862068965517"}],
        "verdict": "holds_up",
        "reason": None,
        "rewrite": None,
    }
    return base | changes


def _fix(**changes):
    fields = {
        "verdict": "needs_a_fix",
        "reason": "rounded_up",
        "numbers": [],
        "rewrite": "About 83% of our departments offer sustainability courses",
    }
    return _answer(**(fields | changes))


def _verify(*answers, claim=None, retriever=None):
    llm = VerdictLLM(*answers)
    verifier = ClaimVerifier(llm, retriever or StubRetriever(), InstitutionConfig(), 0.01)
    return verifier.verify(claim or _claim()), llm


def test_holds_up_cites_the_report():
    result, llm = _verify(_answer())
    assert result.verdict == "holds_up" and result.rewrite is None
    (e,) = result.evidence
    assert (e.chunk_id, e.report_title, e.pages) == ("R_chunk_1", "STARS Report", [19])
    assert e.quote in PASSAGES[1].text  # the report's text, not the LLM's copy of it
    assert len(llm.prompts) == 1


def test_needs_a_fix_has_a_rewrite():
    result, _ = _verify(_fix(), claim=_claim("More than 90% of SNHU departments"))
    assert result.verdict == "needs_a_fix" and result.reason == "rounded_up"
    assert result.rewrite.startswith("About 83%")


def test_no_source_found_returns_only_that():
    result, _ = _verify(_answer(verdict="no_source_found", rewrite="x", reason="incorrect"))
    assert result.model_dump(exclude_defaults=True) == {"verdict": "no_source_found"}


@pytest.mark.parametrize(
    "bad",
    [
        _answer(quote="Percentage of departments: 99"),
        _answer(quote=None),
        _answer(passage="p1"),
        _answer(passage="p9"),
        _answer(numbers=[]),
        _answer(numbers=[{"claim": "83%", "report": "83"}]),
        _fix(reason=None),
    ],
)
def test_unverifiable_answer_is_retried_then_no_source_found(bad):
    result, llm = _verify(bad, bad)
    assert result.verdict == "no_source_found" and "verified" in result.explanation
    assert not result.evidence and len(llm.prompts) == 2
    assert "rejected" in llm.prompts[1]
    assert _verify(bad, _answer())[0].verdict == "holds_up"


def test_llm_cannot_pass_a_wrong_number():
    wrong = _answer(numbers=[{"claim": "90%", "report": "82.75862068965517"}])
    result, _ = _verify(wrong, wrong, claim=_claim("More than 90% of SNHU departments"))
    assert result.verdict == "no_source_found"


def test_rejected_rewrite_keeps_the_finding():
    bad = _fix(rewrite="About 95% of our departments offer sustainability courses")
    result, llm = _verify(bad, bad)
    assert result.verdict == "needs_a_fix" and result.evidence and result.rewrite is None
    assert "95%" in llm.prompts[1]
    # a worse second answer doesn't lose the first one's finding
    assert _verify(bad, _answer(quote="invented"))[0].verdict == "needs_a_fix"


def test_report_date_supports_a_year():
    claim = _claim("In 2026, 83% of SNHU departments offer sustainability courses")
    numbers = [{"claim": "2026", "report": "2026"}, *_answer()["numbers"]]
    assert _verify(_answer(numbers=numbers), claim=claim)[0].verdict == "holds_up"


def test_empty_library_is_an_error_not_a_verdict():
    with pytest.raises(ValueError, match="ingest"):
        _verify(retriever=StubRetriever([]))


def test_llm_sees_percent_signs_the_report_leaves_out():
    trap = _passage(0, "Percentage of electricity from on-site\nsources:\n0.42377\n\nPoints:\n3.0")
    quote = "Percentage of electricity from on-site sources: 0.42377%"
    answer = _fix(passage="p1", quote=quote, rewrite="About 0.4% of our electricity is renewable")
    result, llm = _verify(
        answer, claim=_claim("50% of SNHU electricity is solar"), retriever=StubRetriever([trap])
    )
    assert "0.42377%" in llm.prompts[0] and "3.0%" not in llm.prompts[0]
    # the citation stays as printed
    assert result.verdict == "needs_a_fix" and result.evidence[0].quote.endswith("0.42377")


def test_existing_percent_sign_is_not_doubled():
    passage = _passage(0, "Percentage of fleet:\n2.5%")
    _, llm = _verify(_answer(verdict="no_source_found"), retriever=StubRetriever([passage]))
    assert "2.5%" in llm.prompts[0] and "%%" not in llm.prompts[0]


def test_energy_unit_must_be_the_reports():
    passage = _passage(0, "Total electricity consumption:\n12,886.625")
    answer = _answer(passage="p1", quote=passage.text, numbers=[])
    stub = StubRetriever([passage])
    answer["numbers"] = [{"claim": "12,886", "report": "12,886.625"}]
    ok, _ = _verify(answer, claim=_claim("SNHU used 12,886 MWh"), retriever=stub)
    wrong, llm = _verify(answer, answer, claim=_claim("SNHU used 12,886 kWh"), retriever=stub)
    assert ok.verdict == "holds_up" and wrong.verdict == "no_source_found"
    assert "kWh" in llm.prompts[1]


def test_power_unit_is_not_energy():
    passage = _passage(0, "Total electricity consumption:\n12,886.625")
    answer = _answer(passage="p1", quote=passage.text, numbers=[])
    answer["numbers"] = [{"claim": "12,886", "report": "12,886.625"}]
    claim = _claim("SNHU electricity usage is 12,886 watts")
    result, llm = _verify(answer, answer, claim=claim, retriever=StubRetriever([passage]))
    assert result.verdict == "no_source_found"
    assert "watts" in llm.prompts[1]
