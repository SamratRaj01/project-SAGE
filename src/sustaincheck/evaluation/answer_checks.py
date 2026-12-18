from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from sustaincheck.schemas import Answer, KnownAnswer


@dataclass
class AnswerScore:
    kind: str
    total: int
    answered: int
    cited: int
    misses: list[tuple[str, Answer]] = field(default_factory=list)


def load_unanswerable(path: Path) -> dict[str, list[str]]:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text("utf-8")) or {}


def score_known(kind: str, cases: list[tuple[KnownAnswer, Answer]]) -> AnswerScore:
    """Cited = the known value appears in one of the answer's quotes."""
    score = AnswerScore(kind, len(cases), 0, 0)
    for qa, answer in cases:
        score.answered += answer.found
        value = " ".join(qa.answer.split())
        if any(value in " ".join(e.quote.split()) for e in answer.evidence):
            score.cited += 1
        else:
            score.misses.append((qa.question, answer))
    return score


def score_unanswerable(cases: list[tuple[str, Answer]]) -> AnswerScore:
    """answered counts the questions that should have been declined."""
    wrong = [(q, a) for q, a in cases if a.found]
    return AnswerScore("unanswerable", len(cases), len(wrong), 0, wrong)
