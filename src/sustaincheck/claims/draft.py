from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

from sustaincheck.schemas import Claim, TextSpan

_NUMBER = re.compile(r"(?<!\d)(?:\d{1,3}(?:,\d{3})+(?!\d)|\d+)(?:\.\d+)?%?")
_VARIANTS = ("'\u2018\u2019\u02bc", '"\u201c\u201d', "-\u2010\u2011\u2012\u2013\u2014")


class DraftError(ValueError):
    """The draft can't be checked; the message is for the user."""


def clean_draft(text: str, max_words: int) -> str:
    # category Cf: zero-width, direction-control and tag characters, used to hide instructions
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    text = text.replace("\r\n", "\n").strip()
    words = len(text.split())
    if not words:
        raise DraftError("The draft is empty.")
    if words > max_words:
        raise DraftError(f"The draft has {words:,} words; the limit is {max_words:,}.")
    return text


def find_quote(draft: str, quote: str, start: int = 0) -> tuple[int, int] | None:
    """Where the quote is in the draft, ignoring case, spacing and quote-mark or dash style."""
    words = quote.split()
    if not words:
        return None
    pattern = r"\s+".join("".join(_char_pattern(c) for c in w) for w in words)
    # whole words and whole numbers only: "20%" is not in "120%" or "1.20%"
    if words[0][0].isalnum():
        pattern = r"(?<!\w)(?<!\d[.,])" + pattern
    if words[-1][-1].isalnum():
        pattern += r"(?!\w)(?![.,]\d)"
    m = re.compile(pattern, re.IGNORECASE).search(draft, start)
    return m.span() if m else None


def _char_pattern(char: str) -> str:
    group = next((v for v in _VARIANTS if char in v), None)
    return f"[{re.escape(group)}]" if group else re.escape(char)


def find_numbers(text: str) -> list[TextSpan]:
    return [
        TextSpan(text=m.group(), start=m.start(), end=m.end())
        for m in _NUMBER.finditer(text)
        if not _is_formula(text, m)
    ]


def _is_formula(text: str, m: re.Match[str]) -> bool:
    # the 2 in CO2 or N2O, but not the 2025 in FY2025
    return len(m.group()) == 1 and m.start() > 0 and text[m.start() - 1].isalpha()


def _value(number: str) -> float:
    return float(number.replace(",", "").rstrip("%"))


def uncovered_numbers(draft: str, claims: Iterable[Claim]) -> list[TextSpan]:
    """Numbers no claim covers. A quote alone isn't enough: the claim must state the number too."""
    stated = [(c.start, c.end, {_value(n.text) for n in find_numbers(c.text)}) for c in claims]
    return [
        n
        for n in find_numbers(draft)
        if not any(s <= n.start and n.end <= e and _value(n.text) in vals for s, e, vals in stated)
    ]
