from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from sustaincheck.claims.draft import find_numbers

Bound = Literal["at_least", "at_most", "just_under"]

_SCALES = {"thousand": 10**3, "million": 10**6, "billion": 10**9}
_AFTER = re.compile(r"\s*(percent|thousand|million|billion)\b", re.IGNORECASE)
_BOUNDS: list[tuple[Bound, re.Pattern[str]]] = [
    (bound, re.compile(rf"\b(?:{words})\s+\$?$", re.IGNORECASE))
    for bound, words in (
        ("at_least", "over|more than|above|at least|exceeding|greater than"),
        ("at_most", "under|less than|fewer than|below|at most|up to"),
        ("just_under", "nearly|almost"),
    )
]
# rounding "1.5 billion" to "2 billion" is the kind of drift the tool should catch
_MAX_ROUNDING = Decimal("0.1")


@dataclass(frozen=True)
class Quantity:
    text: str
    value: Decimal
    step: Decimal  # place value of the last printed digit
    percent: bool = False
    year: bool = False
    bound: Bound | None = None


def find_quantities(text: str) -> list[Quantity]:
    return [_quantity(text, n.text, n.start, n.end) for n in find_numbers(text)]


def _quantity(text: str, number: str, start: int, end: int) -> Quantity:
    digits = number.replace(",", "").rstrip("%")
    after = _AFTER.match(text, end)
    unit = after.group(1).lower() if after else ""
    scale = _SCALES.get(unit, 1)
    value = Decimal(digits)
    return Quantity(
        text=number,
        value=value * scale,
        step=Decimal(1).scaleb(-len(digits.partition(".")[2])) * scale,
        percent=number.endswith("%") or unit == "percent",
        year=number.isdigit() and len(number) == 4 and scale == 1 and 1900 <= value <= 2100,
        bound=next((b for b, rule in _BOUNDS if rule.search(text[:start])), None),
    )


def numbers_agree(claim: Quantity, report: Quantity, tolerance: float) -> bool:
    """Whether the report's number supports the claim's. Percentages are never scaled by 100."""
    c, r = claim.value, report.value
    if claim.bound == "at_least":
        return r >= c
    if claim.bound == "at_most":
        return r <= c
    if claim.bound == "just_under" and r > c:
        return False
    if claim.year or c == 0 or (claim.percent and c == 100):
        return r == c
    gap = abs(c - r) / c
    rounded = (r / claim.step).quantize(Decimal(1), ROUND_HALF_UP) * claim.step
    cut = r // claim.step * claim.step
    return gap <= Decimal(str(tolerance)) or (c in (rounded, cut) and gap <= _MAX_ROUNDING)
