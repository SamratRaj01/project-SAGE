import datetime as dt
import locale

import pytest

from sustaincheck.schemas import ChunkHeader, join_header

HEADER = "Southern New Hampshire University (SNHU) | STARS Report | February 2026"


def test_render_both_name_forms(report_info):
    assert ChunkHeader(report=report_info).render() == HEADER


def test_render_without_short_name(report_info):
    info = report_info.model_copy(update={"short_name": None})
    assert ChunkHeader(report=info).render() == (
        "Southern New Hampshire University | STARS Report | February 2026"
    )


def test_render_adds_section_line(report_info):
    h = ChunkHeader(report=report_info, section=["Energy & Climate", "Energy Use"])
    assert h.render() == HEADER + "\nEnergy & Climate > Energy Use"


def test_header_metadata(report_info):
    assert ChunkHeader(report=report_info, pages=[177, 176]).metadata() == {
        "institution": "Southern New Hampshire University",
        "short_name": "SNHU",
        "report_title": "STARS Report",
        "report_date": 20260226,
        "page_start": 176,
        "page_end": 177,
        "header": HEADER,
    }


def test_header_metadata_omits_unknowns(report_info):
    meta = ChunkHeader(report=report_info.model_copy(update={"short_name": None})).metadata()
    assert not {"short_name", "page_start", "page_end", "section"} & meta.keys()


def test_chunk_search_text_keeps_body(make_chunks):
    c = make_chunks("r", ["Total electricity consumption: 12,886.625"])[0]
    assert c.text == "Total electricity consumption: 12,886.625"
    assert c.search_text() == HEADER + "\n\n" + c.text
    assert c.metadata()["source"] == "r" and c.metadata()["header"] == HEADER


def test_join_header_without_header():
    assert join_header(None, "body") == "body"


def test_render_month_ignores_locale(report_info):
    old = locale.setlocale(locale.LC_TIME)
    try:
        locale.setlocale(locale.LC_TIME, "de_DE.UTF-8")
    except locale.Error:
        pytest.skip("de_DE locale not installed")
    try:
        header = ChunkHeader(report=report_info.model_copy(update={"date": dt.date(2026, 3, 1)}))
        assert header.render().endswith("| March 2026")
    finally:
        locale.setlocale(locale.LC_TIME, old)
