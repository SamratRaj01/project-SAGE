import json

import pytest
from typer.testing import CliRunner

from sustaincheck.claims.extractor import ClaimExtractor
from sustaincheck.cli import app
from sustaincheck.config import InstitutionConfig
from sustaincheck.interfaces import LLMError
from sustaincheck.pipelines.check_draft import check_draft
from sustaincheck.schemas import ClaimVerdict

DRAFT = "We earned a Silver rating in 2026."
CLAIM = ("SNHU earned a Silver rating", "We earned a Silver rating")


@pytest.fixture
def draft_file(tmp_path, monkeypatch, scripted_llm):
    # never the real client: the developer's .env may hold a key
    monkeypatch.setattr("sustaincheck.factory.build_llm", lambda s: scripted_llm(CLAIM))
    path = tmp_path / "d.txt"
    path.write_text(DRAFT, encoding="utf-8")
    return path


def _check(*args):
    return CliRunner().invoke(app, ["check", "--extract-only", *map(str, args)])


def test_check_draft_result(scripted_llm):
    extractor = ClaimExtractor(scripted_llm(CLAIM), InstitutionConfig(), 50)
    a = check_draft("We earned a \u200bSilver rating in 2026.", extractor, max_words=100)
    b = check_draft(DRAFT, extractor, max_words=100)
    assert a.model == "scripted" and len(a.claims) == 1
    assert [n.text for n in a.not_checked] == ["2026"]
    assert a.draft_hash == b.draft_hash and len(a.draft_hash) == 64


def test_every_claim_gets_a_verdict(scripted_llm):
    class StubVerifier:
        def verify(self, claim):
            return ClaimVerdict(verdict="no_source_found")

    extractor = ClaimExtractor(scripted_llm(CLAIM), InstitutionConfig(), 50)
    result = check_draft(DRAFT, extractor, max_words=100, verifier=StubVerifier())
    assert [c.result.verdict for c in result.claims] == ["no_source_found"]


def test_cli_json_is_valid(draft_file):
    result = _check(draft_file, "--json")
    assert result.exit_code == 0
    assert json.loads(result.stdout)["claims"][0]["text"] == CLAIM[0]


def test_cli_lists_claims_and_unchecked_numbers(draft_file):
    output = _check(draft_file).output
    assert CLAIM[0] in output and "Not checked: 2026" in output


@pytest.mark.parametrize("content", [b"", b"\xff\xfe\x00bad"])
def test_cli_bad_draft_is_a_clean_message(draft_file, content):
    draft_file.write_bytes(content)
    result = _check(draft_file)
    assert result.exit_code == 1
    assert "Error:" in result.output and "Traceback" not in result.output


@pytest.mark.parametrize(
    "command", [["check", "--extract-only"], ["eval-claims", "--extract-only"]]
)
def test_cli_llm_failure_is_a_clean_message(draft_file, monkeypatch, scripted_llm, command):
    def fail(self, **kwargs):
        raise LLMError("limit reached")

    monkeypatch.setattr(scripted_llm, "complete", fail)
    args = [*command, str(draft_file)] if command[0] == "check" else command
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1 and "Error: limit reached" in result.output
