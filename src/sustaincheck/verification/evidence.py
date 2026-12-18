from __future__ import annotations

import re

from sustaincheck.claims.draft import find_quote
from sustaincheck.schemas import Evidence, SearchResult

# STARS prints "Percentage of X:\n0.42" for 0.42%, which the LLM reads as 42%
_PERCENT_FIELD = re.compile(r"(\bpercentage\b[^:]{1,200}:\s*\d[\d,]*(?:\.\d+)?)(?![\d.,%])", re.I)

# STARS gives energy in MWh but rarely prints the unit next to the number; watts measure power
_OTHER_ENERGY_UNIT = re.compile(
    r"\b(kWh|GWh|MMBtu|Btu|therms?|kW|MW|(?:kilo|mega)?watts?(?![- ]hours?))\b", re.I
)


def with_percent_signs(text: str) -> str:
    return _PERCENT_FIELD.sub(r"\1%", text)


def other_energy_unit(text: str) -> str | None:
    unit = _OTHER_ENERGY_UNIT.search(text)
    return unit.group() if unit else None


def find_evidence(
    passages: dict[str, SearchResult], passage: str | None, quote: str | None
) -> Evidence | None:
    found = passages.get(passage or "")
    if found is None:
        return None
    quote = quote or ""
    # second try without the percent signs added for the LLM
    span = find_quote(found.text, quote) or find_quote(found.text, re.sub(r"(?<=\d)%", "", quote))
    if span is None:
        return None
    return Evidence(
        chunk_id=found.id,
        source=found.source,
        report_title=found.report_title or found.source,
        report_date=found.report_date,
        pages=found.pages,
        quote=found.text[slice(*span)],
        passage=found.text,
    )
