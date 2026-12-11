from types import SimpleNamespace

import pytest

from sustaincheck.config import Settings
from sustaincheck.factory import build_llm
from sustaincheck.interfaces import LLMError
from sustaincheck.llm.gemini import GeminiLLM
from sustaincheck.schemas import ExtractedClaims

GOOD = '{"claims": [{"text": "t", "quote": "q", "type": "rating"}]}'


def _reply(text=GOOD, status="completed"):
    return SimpleNamespace(status=status, output_text=text)


def _llm(*replies):
    """A GeminiLLM whose SDK client plays back replies (or raises them)."""
    llm = GeminiLLM("gemini-x", "key")
    calls, queue = [], list(replies)

    def create(**kwargs):
        calls.append(kwargs)
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    llm._client = SimpleNamespace(interactions=SimpleNamespace(create=create))
    return llm, calls


def _complete(llm):
    return llm.complete(system="S", user="U", schema=ExtractedClaims)


def _api_error(status_code, message="{'secret': 'body'}"):
    error = RuntimeError(message)
    error.status_code = status_code
    return error


def test_returns_validated_output():
    llm, calls = _llm(_reply())
    assert _complete(llm).claims[0].type == "rating"
    assert calls[0]["model"] == "gemini-x" and calls[0]["system_instruction"] == "S"
    assert calls[0]["response_format"]["schema"] == ExtractedClaims.model_json_schema()


def test_drafts_are_not_stored_by_google():
    llm, calls = _llm(_reply())
    _complete(llm)
    assert calls[0]["store"] is False


def test_bad_output_is_retried_once():
    llm, calls = _llm(_reply("{}"), _reply())
    assert _complete(llm).claims and len(calls) == 2
    llm, calls = _llm(_reply("{}"), _reply("not json"))
    with pytest.raises(LLMError, match="expected format"):
        _complete(llm)
    assert len(calls) == 2


def test_cut_off_answer_is_an_error_not_a_short_list():
    llm, _ = _llm(_reply(status="incomplete"))
    with pytest.raises(LLMError, match="incomplete"):
        _complete(llm)


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (_api_error(400, "API_KEY_INVALID"), "rejected the API key"),
        (_api_error(403), "rejected the API key"),
        (_api_error(429), "limit"),
        (_api_error(404), "gemini-x"),
        (_api_error(500), "500"),
        (ConnectionError("refused"), "ConnectionError"),
    ],
)
def test_api_errors_are_clear(error, message):
    llm, _ = _llm(error)
    with pytest.raises(LLMError, match=message) as e:
        _complete(llm)
    assert "secret" not in str(e.value)


def test_build_llm(monkeypatch):
    monkeypatch.delenv("SUSTAINCHECK_LLM__API_KEY", raising=False)
    with pytest.raises(ValueError, match="SUSTAINCHECK_LLM__API_KEY"):
        build_llm(Settings(_env_file=None))
    monkeypatch.setenv("SUSTAINCHECK_LLM__API_KEY", "secret-value")
    settings = Settings(_env_file=None)
    assert build_llm(settings).model == settings.llm.model == "gemini-3.5-flash-lite"
    assert "secret-value" not in settings.model_dump_json()
    monkeypatch.setenv("SUSTAINCHECK_LLM__PROVIDER", "other")
    with pytest.raises(ValueError, match="'other'"):
        build_llm(Settings(_env_file=None))
