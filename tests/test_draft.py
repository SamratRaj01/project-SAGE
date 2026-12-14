import pytest

from sustaincheck.claims.draft import (
    DraftError,
    clean_draft,
    find_numbers,
    find_quote,
    uncovered_numbers,
)
from sustaincheck.schemas import Claim


def _numbers(text):
    return [n.text for n in find_numbers(text)]


def _claim(draft, quote, text):
    start, end = find_quote(draft, quote)
    return Claim(id="c", text=text, quote=quote, start=start, end=end, type="number")


def test_clean_draft_removes_hidden_characters():
    assert clean_draft("﻿Sil​ver‮ rating\r\n", 10) == "Silver rating"


@pytest.mark.parametrize("text", ["", "  \n", "​"])
def test_empty_draft_is_refused(text):
    with pytest.raises(DraftError, match="empty"):
        clean_draft(text, 10)


def test_long_draft_is_refused():
    assert clean_draft("a b c", 3) == "a b c"
    with pytest.raises(DraftError, match="4 words.*3"):
        clean_draft("a b c d", 3)


@pytest.mark.parametrize("draft", ["up 120% now", "up 1.20% now", "up 1,20% now"])
def test_quote_does_not_match_inside_a_bigger_number(draft):
    assert find_quote(draft, "20%") is None


def test_quote_matches_despite_spacing_quote_marks_and_case():
    draft = "Today SNHU’s  energy\nuse fell."
    span = find_quote(draft, "snhu's energy use")
    assert span and draft[slice(*span)] == "SNHU’s  energy\nuse"


def test_empty_or_invented_quote_is_not_found():
    assert find_quote("some draft", "  ") is None
    assert find_quote("some draft", "another text") is None


def test_find_numbers():
    assert _numbers("12,886.625 MWh, 20% in 2026. $5") == ["12,886.625", "20%", "2026", "5"]
    assert _numbers("2024,2025 and FY2025") == ["2024", "2025", "2025"]
    assert _numbers("CO2 and N2O") == []


def test_uncovered_numbers():
    draft = "We cut waste 20% and planted 1,200 trees."
    claim = _claim(draft, "We cut waste 20%", "SNHU cut waste 20%")
    assert [n.text for n in uncovered_numbers(draft, [claim])] == ["1,200"]


def test_whole_sentence_quote_does_not_hide_a_number():
    draft = "We cut waste 20% and planted 1,200 trees."
    claim = _claim(draft, draft, "SNHU cut waste by 20 percent")
    assert [n.text for n in uncovered_numbers(draft, [claim])] == ["1,200"]
