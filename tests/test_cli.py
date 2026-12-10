import pytest
from typer.testing import CliRunner

from sustaincheck.cli import app
from sustaincheck.config import get_settings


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
