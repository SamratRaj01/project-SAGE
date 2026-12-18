import datetime as dt

import pytest
from typer.testing import CliRunner

from sustaincheck.cli import app
from sustaincheck.config import get_settings
from sustaincheck.schemas import Answer, Evidence


@pytest.fixture
def reports_env(tmp_path, monkeypatch):
    reports = tmp_path / "reports.yaml"
    reports.write_text("R:\n  institution: I\n  title: T\n  date: 2026-02-26\n")
    monkeypatch.setenv("SUSTAINCHECK_PATHS__REPORTS", str(reports))
    for name in ("build_chunker", "build_embedder", "build_store"):
        monkeypatch.setattr(
            f"sustaincheck.factory.{name}", lambda *a, **k: pytest.fail("model loaded first")
        )
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def test_ingest_checks_reports_before_loading_models(reports_env):
    result = CliRunner().invoke(app, ["ingest", str(reports_env / "NEW.pdf")])
    assert result.exit_code == 1
    assert "No entry for NEW" in result.output
    assert result.exception is None or isinstance(result.exception, SystemExit)


def test_ingest_bad_entry_is_a_clean_message(reports_env):
    (reports_env / "reports.yaml").write_text("R:\n  institution: I\n  title: T\n  date: soon\n")
    result = CliRunner().invoke(app, ["ingest", str(reports_env / "R.pdf")])
    assert result.exit_code == 1
    assert "Bad entry for R" in result.output and "Traceback" not in result.output


ANSWER = Answer(
    question="How much electricity did SNHU use?",
    model="scripted",
    answered_at=dt.datetime(2026, 12, 17, tzinfo=dt.UTC),
    found=True,
    text="SNHU used about 12,900 MWh.",
    evidence=[
        Evidence(
            chunk_id="R_chunk_1",
            source="R",
            report_title="STARS Report",
            report_date=dt.date(2026, 2, 26),
            pages=[12],
            quote="Total electricity consumption:\n12,886.625",
            passage="Total electricity consumption:\n12,886.625",
        )
    ],
)


class StubAnswerer:
    def __init__(self, error=None):
        self.error = error

    def answer(self, question):
        if self.error:
            raise self.error
        return ANSWER


@pytest.fixture
def ask(monkeypatch):
    def run(*args, answerer=None):
        monkeypatch.setattr(
            "sustaincheck.factory.build_answerer", lambda *a, **k: answerer or StubAnswerer()
        )
        return CliRunner().invoke(app, ["ask", *args])

    return run


def test_ask_prints_the_answer_and_its_sources(ask):
    result = ask("How much electricity did SNHU use?")
    assert result.exit_code == 0
    assert "SNHU used about 12,900 MWh." in result.output
    assert "source: STARS Report, 2026-02-26, p. 12" in result.output
    assert 'quote: "Total electricity consumption: 12,886.625"' in result.output


def test_ask_json_is_the_full_answer(ask):
    result = ask("How much electricity did SNHU use?", "--json")
    assert Answer.model_validate_json(result.output) == ANSWER


def test_ask_error_is_a_clean_message(ask):
    error = ValueError("The report library is empty. Run `sustaincheck ingest` first.")
    result = ask("q", answerer=StubAnswerer(error))
    assert result.exit_code == 1
    assert "Error: The report library is empty" in result.output
    assert "Traceback" not in result.output
