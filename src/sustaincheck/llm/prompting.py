from __future__ import annotations

import hashlib


def data_block(name: str, text: str) -> str:
    # a tag the writer can't guess, so the text can't close the block early
    tag = f"{name}-{hashlib.sha256(text.encode()).hexdigest()[:12]}"
    return f"<{tag}>\n{text}\n</{tag}>"
