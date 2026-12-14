import pytest

from sustaincheck.config import Settings
from sustaincheck.evaluation.claim_checks import (
    DraftCase,
    ExpectedClaim,
    load_test_drafts,
    score_extraction,
    score_verdicts,
)
from sustaincheck.schemas import Claim, ClaimVerdict


def _case(draft, *quotes):
    expected = [ExpectedClaim(quote=q, type="number", verdict="holds_up") for q in quotes]
    return DraftCase(id="d", draft=draft, claims=expected)


def _found(draft, *quotes):
    return [
        Claim(id=q, text=q, quote=q, start=draft.index(q), end=draft.index(q) + len(q), type="date")
        for q in quotes
    ]


def test_score_counts_missed_and_extra():
    draft = "aaaa bbbb cccc"
    score = score_extraction(_case(draft, "aaaa", "bbbb"), _found(draft, "bbbb", "cccc"))
    assert [c.quote for c in score.missed] == ["aaaa"]
    assert [c.quote for c in score.extra] == ["cccc"]
    assert score.found == 1 and score.wrong_type == 1


def test_one_broad_claim_counts_once():
    draft = "aaaa and bbbb"
    score = score_extraction(_case(draft, "aaaa", "bbbb"), _found(draft, draft))
    assert score.found == 1 and len(score.missed) == 1


def test_score_verdicts():
    draft = "good bad1 bad2 lost"
    case = _case(draft, "good", "bad1", "bad2", "lost")
    for expected in case.claims[1:]:
        expected.verdict = "no_source_found"
    claims = _found(draft, "good", "bad1", "bad2")
    flagged = ClaimVerdict(verdict="no_source_found")
    claims[0].result = claims[1].result = flagged
    claims[2].result = ClaimVerdict.model_construct(verdict="holds_up")
    score = score_verdicts(case, claims)
    # a wrong claim that was never extracted counts as not caught
    assert (score.wrong, score.caught) == (3, 1)
    assert (score.correct, score.false_alarms) == (1, 1)
    assert score.same_verdict == 1


def test_expected_quote_must_be_in_the_draft():
    with pytest.raises(ValueError, match="not in the draft"):
        _case("aaaa", "zzzz")


def test_committed_drafts_load():
    cases = load_test_drafts(Settings(_env_file=None).paths.test_drafts)
    assert len(cases) >= 30 and any(not c.claims for c in cases)
    verdicts = {claim.verdict for c in cases for claim in c.claims}
    assert verdicts == {"holds_up", "needs_a_fix", "no_source_found"}
