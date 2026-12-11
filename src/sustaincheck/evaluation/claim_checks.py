from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Self

import yaml
from pydantic import BaseModel, ConfigDict, TypeAdapter, model_validator

from sustaincheck.claims.draft import find_quote
from sustaincheck.schemas import Claim, ClaimType, FixReason, Verdict


class ExpectedClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quote: str
    type: ClaimType
    verdict: Verdict
    reason: FixReason | None = None


class DraftCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    draft: str
    claims: list[ExpectedClaim] = []

    @model_validator(mode="after")
    def _quotes_exist(self) -> Self:
        for c in self.claims:
            if find_quote(self.draft, c.quote) is None:
                raise ValueError(f"{self.id}: {c.quote!r} is not in the draft")
        return self


@dataclass
class ExtractionScore:
    found: int
    wrong_type: int
    missed: list[ExpectedClaim]
    extra: list[Claim]


def load_test_drafts(path: Path) -> list[DraftCase]:
    return TypeAdapter(list[DraftCase]).validate_python(yaml.safe_load(path.read_text("utf-8")))


def score_extraction(case: DraftCase, claims: list[Claim]) -> ExtractionScore:
    """Pairs each expected claim with at most one found claim, best overlap first."""
    spans = [find_quote(case.draft, e.quote) or (0, 0) for e in case.claims]
    pairs = sorted(
        (
            (_overlap(span, (c.start, c.end)), i, j)
            for i, span in enumerate(spans)
            for j, c in enumerate(claims)
        ),
        reverse=True,
    )
    matched: dict[int, int] = {}
    for overlap, i, j in pairs:
        if overlap >= 0.5 and i not in matched and j not in matched.values():
            matched[i] = j
    return ExtractionScore(
        found=len(matched),
        wrong_type=sum(case.claims[i].type != claims[j].type for i, j in matched.items()),
        missed=[e for i, e in enumerate(case.claims) if i not in matched],
        extra=[c for j, c in enumerate(claims) if j not in matched.values()],
    )


@dataclass
class VerdictScore:
    wrong: int = 0  # expected claims a person would flag
    caught: int = 0
    correct: int = 0  # expected claims that hold up
    false_alarms: int = 0
    same_verdict: int = 0


def score_verdicts(case: DraftCase, claims: list[Claim]) -> VerdictScore:
    score = VerdictScore()
    for expected in case.claims:
        span = find_quote(case.draft, expected.quote) or (0, 0)
        verdicts = [
            c.result.verdict for c in claims if c.result and _overlap(span, (c.start, c.end)) >= 0.5
        ]
        # a claim split in two is flagged if either half is
        flagged = [v for v in verdicts if v != "holds_up"]
        if expected.verdict == "holds_up":
            score.correct += 1
            score.false_alarms += bool(flagged)
        else:
            score.wrong += 1
            score.caught += bool(flagged)
        score.same_verdict += bool(verdicts) and (flagged or verdicts)[0] == expected.verdict
    return score


def _overlap(a: tuple[int, int], b: tuple[int, int]) -> float:
    # share of the shorter span, so a longer quote of the same claim still matches
    shared = min(a[1], b[1]) - max(a[0], b[0])
    return shared / max(1, min(a[1] - a[0], b[1] - b[0]))
