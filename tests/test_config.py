import pytest
from pydantic import ValidationError

from sustaincheck.config import PROJECT_ROOT, Settings, without_reranking


# _env_file=None: ignore the developer's local .env
def test_yaml_defaults_load():
    s = Settings(_env_file=None)
    assert s.embedding.model_name == "Qwen/Qwen3-Embedding-0.6B"
    assert s.chunking.max_tokens == 256
    assert s.chunking.tokenizer is None


def test_paths_are_absolute_under_project_root():
    s = Settings(_env_file=None)
    assert s.paths.raw_dir.is_absolute()
    assert s.paths.raw_dir.is_relative_to(PROJECT_ROOT)
    assert s.paths.eval_unanswerable == PROJECT_ROOT / "config" / "eval_unanswerable.yaml"


def test_env_var_overrides_yaml(monkeypatch):
    monkeypatch.setenv("SUSTAINCHECK_CHUNKING__MAX_TOKENS", "321")
    monkeypatch.setenv("SUSTAINCHECK_EMBEDDING__DEVICE", "cpu")
    s = Settings(_env_file=None)
    assert s.chunking.max_tokens == 321
    assert s.embedding.device == "cpu"


def test_max_tokens_must_be_positive(monkeypatch):
    monkeypatch.setenv("SUSTAINCHECK_CHUNKING__MAX_TOKENS", "0")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_reranking_defaults():
    r = Settings(_env_file=None).reranking
    assert r.enabled is True
    assert r.model_name == "cross-encoder/ms-marco-MiniLM-L-6-v2"
    assert r.candidates == 20


def test_reranking_candidates_must_be_positive(monkeypatch):
    monkeypatch.setenv("SUSTAINCHECK_RERANKING__CANDIDATES", "0")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_without_reranking_copies():
    s = Settings(_env_file=None)
    off = without_reranking(s)
    assert off.reranking.enabled is False and s.reranking.enabled is True
