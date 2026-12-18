import datetime as dt

import pytest
from pydantic import ValidationError

from sustaincheck.schemas import CheckResult, Claim, ClaimVerdict, Evidence, ExtractedClaims

EVIDENCE = Evidence(
    chunk_id="R_chunk_1",
    source="R",
    report_title="STARS Report",
    report_date=dt.date(2026, 2, 26),
    pages=[19],
    quote="82.758",
    passage="Percentage: 82.758",
)


def _claim(result=None):
    return Claim(id="c1", text="t", quote="q", start=0, end=1, type="number", result=result)


def test_check_result_survives_json():
    verdict = ClaimVerdict(
        verdict="needs_a_fix", reason="rounded_up", evidence=[EVIDENCE], rewrite="About 83%"
    )
    result = CheckResult(
        draft_hash="h",
        model="m",
        checked_at=dt.datetime(2026, 12, 10, tzinfo=dt.UTC),
        claims=[_claim(verdict), _claim()],
    )
    assert result.schema_version == "1.0"
    assert CheckResult.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize(
    "fields",
    [
        {"verdict": "holds_up"},
        {"verdict": "holds_up", "evidence": [EVIDENCE], "rewrite": "x"},
        {"verdict": "holds_up", "evidence": [EVIDENCE], "reason": "incorrect"},
        {"verdict": "needs_a_fix", "reason": "incorrect", "rewrite": "x"},
        {"verdict": "needs_a_fix", "evidence": [EVIDENCE], "rewrite": "x"},
        {"verdict": "no_source_found", "evidence": [EVIDENCE]},
        {"verdict": "no_source_found", "rewrite": "x"},
        {"verdict": "no_source_found", "reason": "incorrect"},
    ],
)
def test_inconsistent_verdicts_are_rejected(fields):
    with pytest.raises(ValidationError):
        ClaimVerdict(**fields)


def test_valid_verdicts():
    ClaimVerdict(verdict="holds_up", evidence=[EVIDENCE])
    ClaimVerdict(verdict="no_source_found", explanation="Not in any report.")
    # a rejected rewrite leaves the finding without one
    ClaimVerdict(verdict="needs_a_fix", reason="incorrect", evidence=[EVIDENCE])


def test_llm_output_with_an_unknown_type_is_rejected():
    with pytest.raises(ValidationError):
        ExtractedClaims.model_validate({"claims": [{"text": "t", "quote": "q", "type": "opinion"}]})
