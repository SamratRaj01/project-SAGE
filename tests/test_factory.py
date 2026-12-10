import pytest

from sustaincheck.config import Settings
from sustaincheck.factory import build_reranker


def test_reranking_off_constructs_nothing(monkeypatch):
    monkeypatch.setenv("SUSTAINCHECK_RERANKING__ENABLED", "false")
    monkeypatch.setattr(
        "sustaincheck.factory.CrossEncoderReranker",
        lambda *a, **k: pytest.fail("reranker built while off"),
    )
    assert build_reranker(Settings(_env_file=None)) is None


def test_sentence_transformers_floor_has_activation_fn():
    # CrossEncoder.predict(activation_fn=...) exists from sentence-transformers 4.0
    import re
    import tomllib

    from sustaincheck.config import PROJECT_ROOT

    deps = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text())["project"]["dependencies"]
    spec = next(d for d in deps if d.startswith("sentence-transformers"))
    assert int(re.search(r">=(\d+)", spec).group(1)) >= 4
