from __future__ import annotations

from functools import lru_cache

import tiktoken

from sustaincheck.schemas import Chunk


@lru_cache(maxsize=4)
def _get_encoding(name: str) -> tiktoken.Encoding:
    return tiktoken.get_encoding(name)


def chunk_text(
    text: str, max_tokens: int = 500, overlap: int = 50, encoding_name: str = "cl100k_base"
) -> list[str]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("text must be a non-empty string")
    if max_tokens <= 0:
        raise ValueError("max_tokens must be > 0")
    if overlap < 0 or overlap >= max_tokens:
        raise ValueError("overlap must be >= 0 and smaller than max_tokens")

    encoding = _get_encoding(encoding_name)
    tokens = encoding.encode(text)

    chunks: list[str] = []
    step = max_tokens - overlap
    for start in range(0, len(tokens), step):
        chunk = encoding.decode(tokens[start : start + max_tokens]).strip()
        if chunk:
            chunks.append(chunk)
        if start + max_tokens >= len(tokens):
            break
    return chunks


def make_chunk_id(source: str, index: int) -> str:
    return f"{source}_chunk_{index}"


def build_chunks(
    text: str,
    source: str,
    max_tokens: int = 500,
    overlap: int = 50,
    encoding_name: str = "cl100k_base",
) -> list[Chunk]:
    pieces = chunk_text(text, max_tokens, overlap, encoding_name)
    if not pieces:
        raise ValueError(f"Chunking produced no chunks for {source}")
    return [
        Chunk(id=make_chunk_id(source, i), text=piece, source=source, chunk_index=i)
        for i, piece in enumerate(pieces)
    ]
