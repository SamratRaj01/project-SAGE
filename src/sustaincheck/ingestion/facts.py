from __future__ import annotations

import re
from collections.abc import Sequence

from sustaincheck.schemas import Chunk, fact_id

_INLINE = re.compile(r"(?P<label>[^:]{3,250}): +(?P<value>[$-]?\d[\d,.]*%?)")
_LINK = re.compile(r"://|\]\(")
MAX_LABEL, MAX_VALUE = 250, 80


def find_facts(text: str) -> list[str]:
    """Form fields with a number in them, as "label: value". Values are copied, never reworded."""
    lines = [s for line in text.splitlines() if (s := line.strip().removeprefix("- ").strip())]
    facts = []
    for line, following in zip(lines, [*lines[1:], ""], strict=True):
        if _INLINE.fullmatch(line):
            facts.append(line)
        elif line.endswith(":") and len(line) <= MAX_LABEL and _is_value(following):
            # "The tool calculates the following figure: Points earned:" -> "Points earned"
            label = line.removesuffix(":").rsplit(": ", 1)[-1].rstrip()
            facts.append(f"{label}: {following}")
    return facts


def _is_value(line: str) -> bool:
    return (
        len(line) <= MAX_VALUE
        and not line.endswith(":")
        and not _LINK.search(line)
        and bool(re.search(r"\d", line))
    )


def build_facts(chunks: Sequence[Chunk]) -> list[Chunk]:
    """One entry per fact, with its passage's `chunk_index`. A fact a report repeats is kept
    once, or its copies would fill the results."""
    seen = set[str]()
    facts = []
    for chunk in chunks:
        for i, text in enumerate(find_facts(chunk.text)):
            if text not in seen:
                seen.add(text)
                facts.append(chunk.model_copy(update={"id": fact_id(chunk.id, i), "text": text}))
    return facts
