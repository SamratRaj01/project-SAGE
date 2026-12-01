import pytest
from pydantic import ValidationError

from sustaincheck.config import PROJECT_ROOT, Settings


# _env_file=None: ignore the developer's local .env
def test_yaml_defaults_load():
    s = Settings(_env_file=None)
    assert s.embedding.model_name == "Qwen/Qwen3-Embedding-0.6B"
    assert s.chunking.max_tokens == 500


def test_paths_are_absolute_under_project_root():
    s = Settings(_env_file=None)
    assert s.paths.raw_dir.is_absolute()
    assert s.paths.raw_dir.is_relative_to(PROJECT_ROOT)


def test_env_var_overrides_yaml(monkeypatch):
    monkeypatch.setenv("SUSTAINCHECK_CHUNKING__MAX_TOKENS", "321")
    monkeypatch.setenv("SUSTAINCHECK_EMBEDDING__DEVICE", "cpu")
    s = Settings(_env_file=None)
    assert s.chunking.max_tokens == 321
    assert s.embedding.device == "cpu"


def test_overlap_must_be_smaller_than_chunk(monkeypatch):
    monkeypatch.setenv("SUSTAINCHECK_CHUNKING__OVERLAP", "600")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
