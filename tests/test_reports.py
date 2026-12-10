import datetime as dt

import pytest

from sustaincheck.ingestion.reports import load_reports
from sustaincheck.schemas import ReportInfo


def test_load_reports(tmp_path):
    p = tmp_path / "reports.yaml"
    p.write_text(
        "R:\n  institution: Southern New Hampshire University\n  short_name: SNHU\n"
        "  title: STARS Report\n  date: 2026-02-26\n"
    )
    assert load_reports(p)["R"] == ReportInfo(
        source="R",
        institution="Southern New Hampshire University",
        short_name="SNHU",
        title="STARS Report",
        date=dt.date(2026, 2, 26),
    )


def test_load_reports_missing_file_is_empty(tmp_path):
    assert load_reports(tmp_path / "nope.yaml") == {}


def test_bad_date_names_the_source(tmp_path):
    p = tmp_path / "reports.yaml"
    p.write_text("BAD_REPORT:\n  institution: X\n  title: T\n  date: Feb 26 2026\n")
    with pytest.raises(ValueError, match="BAD_REPORT"):
        load_reports(p)


def test_committed_reports_file_has_stars():
    from sustaincheck.config import Settings

    info = load_reports(Settings(_env_file=None).paths.reports)["SNHU_STARS_2026"]
    assert info.date == dt.date(2026, 2, 26) and info.short_name == "SNHU"


def test_misspelled_key_names_the_source(tmp_path):
    path = tmp_path / "r.yaml"
    path.write_text("X:\n  institution: I\n  short_nmae: S\n  title: T\n  date: 2026-02-26\n")
    with pytest.raises(ValueError, match="X"):
        load_reports(path)


def test_entry_that_is_not_a_mapping_names_the_source(tmp_path):
    path = tmp_path / "r.yaml"
    path.write_text("X: foo\n")
    with pytest.raises(ValueError, match="X"):
        load_reports(path)
