import datetime as dt

from sustaincheck.schemas import SearchResult
from sustaincheck.verification.evidence import find_evidence, other_energy_unit, with_percent_signs

PASSAGE = SearchResult(
    id="R_chunk_3",
    text="Intro.\nTotal: 12,886.625\nPercentage of students:\n0.56",
    source="R",
    chunk_index=3,
    score=0.5,
    report_title="STARS Report",
    report_date=dt.date(2026, 2, 26),
    pages=[12],
)


def test_with_percent_signs_marks_stars_percent_fields():
    assert with_percent_signs("Percentage of students:\n0.56") == "Percentage of students:\n0.56%"
    assert with_percent_signs("Points: 6.6") == "Points: 6.6"


def test_other_energy_unit():
    assert other_energy_unit("12,886 kWh of electricity") == "kWh"
    assert other_energy_unit("12,886 MWh") is None


def test_power_units_are_not_energy():
    assert other_energy_unit("electricity usage is 10 watt") == "watt"
    assert other_energy_unit("a cogen that generates ~ 60 kW") == "kW"
    assert other_energy_unit("2 megawatts of solar") == "megawatts"
    assert other_energy_unit("12,886 megawatt-hours") is None
    assert other_energy_unit("12,886 kilowatt hours") is None


def test_find_evidence_returns_the_passage_text_span():
    e = find_evidence({"p1": PASSAGE}, "p1", "Total: 12,886.625")
    assert e is not None
    assert (e.chunk_id, e.quote, e.pages) == ("R_chunk_3", "Total: 12,886.625", [12])
    assert (e.report_title, e.report_date) == ("STARS Report", dt.date(2026, 2, 26))
    assert e.passage == PASSAGE.text


def test_find_evidence_accepts_a_quote_with_added_percent_signs():
    e = find_evidence({"p1": PASSAGE}, "p1", "Percentage of students: 0.56%")
    assert e is not None and e.quote == "Percentage of students:\n0.56"


def test_find_evidence_rejects_unknown_passage_and_missing_quote():
    assert find_evidence({"p1": PASSAGE}, "p9", "Total: 12,886.625") is None
    assert find_evidence({"p1": PASSAGE}, "p1", "not there") is None
    assert find_evidence({"p1": PASSAGE}, None, None) is None
