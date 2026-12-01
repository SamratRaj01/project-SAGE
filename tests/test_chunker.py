import pytest
import tiktoken

from sustaincheck.ingestion.chunker import build_chunks, chunk_text

TEXT = " ".join(f"word{i}" for i in range(2000))


def test_chunks_respect_max_tokens():
    enc = tiktoken.get_encoding("cl100k_base")
    chunks = chunk_text(TEXT, max_tokens=100, overlap=10)
    assert len(chunks) > 1
    assert all(len(enc.encode(c)) <= 100 for c in chunks)


def test_chunks_cover_start_and_end():
    chunks = chunk_text(TEXT, max_tokens=100, overlap=10)
    assert chunks[0].startswith("word0")
    assert chunks[-1].endswith("word1999")


def test_short_text_is_one_chunk():
    assert chunk_text("hello world", max_tokens=100, overlap=10) == ["hello world"]


@pytest.mark.parametrize(
    "text, max_tokens, overlap",
    [("", 100, 10), ("   ", 100, 10), ("x", 0, 0), ("x", 100, 100), ("x", 100, -1)],
)
def test_invalid_input_raises(text, max_tokens, overlap):
    with pytest.raises(ValueError):
        chunk_text(text, max_tokens=max_tokens, overlap=overlap)


def test_build_chunks_ids_and_metadata():
    chunks = build_chunks(TEXT, source="report", max_tokens=100, overlap=10)
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert chunks[0].id == "report_chunk_0"
    assert chunks[0].metadata() == {"source": "report", "chunk_index": 0}
