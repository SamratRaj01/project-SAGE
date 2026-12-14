from __future__ import annotations

import datetime as dt
import hashlib

from sustaincheck.claims.draft import clean_draft, uncovered_numbers
from sustaincheck.claims.extractor import ClaimExtractor
from sustaincheck.schemas import CheckResult
from sustaincheck.verification.verifier import ClaimVerifier


def check_draft(
    text: str,
    extractor: ClaimExtractor,
    max_words: int,
    verifier: ClaimVerifier | None = None,
) -> CheckResult:
    """Without a verifier, claims are listed but get no verdict."""
    draft = clean_draft(text, max_words)
    claims = extractor.extract(draft)
    if verifier:
        claims = [c.model_copy(update={"result": verifier.verify(c)}) for c in claims]
    return CheckResult(
        draft_hash=hashlib.sha256(draft.encode()).hexdigest(),
        model=extractor.llm.model,
        checked_at=dt.datetime.now(dt.UTC),
        claims=claims,
        not_checked=uncovered_numbers(draft, claims),
    )
