from typing import Any

import pytest
from docling_core.transforms.chunker.tokenizer.base import BaseTokenizer
from docling_core.types.doc import DocItemLabel, DoclingDocument

from sustaincheck.ingestion.chunker import DocumentChunker


class WordTokenizer(BaseTokenizer):
    """One token per word, so tests need no model download."""

    max_tokens: int = 40

    def count_tokens(self, text: str) -> int:
        return len(text.split())

    def get_max_tokens(self) -> int:
        return self.max_tokens

    def get_tokenizer(self) -> Any:
        return self.count_tokens


def _doc() -> DoclingDocument:
    doc = DoclingDocument(name="report")
    doc.add_heading("Date Submitted: Feb. 26, 2026 Rating: Silver Score: 53.98")
    doc.add_heading("Energy")
    doc.add_heading("Total electricity consumption:")
    doc.add_text(label=DocItemLabel.TEXT, text="12,886.625")
    doc.add_heading("Narrative")
    doc.add_text(label=DocItemLabel.TEXT, text=" ".join(f"word{i}" for i in range(100)))
    return doc


def test_heading_without_body_is_kept():
    text = "\n".join(DocumentChunker(WordTokenizer(), pack=False).chunk_texts(_doc()))
    assert "Feb. 26, 2026" in text


def test_value_is_embedded_with_its_heading():
    texts = DocumentChunker(WordTokenizer(), pack=False).chunk_texts(_doc())
    assert any("Total electricity consumption:" in t and "12,886.625" in t for t in texts)


@pytest.mark.parametrize("pack", [False, True])
def test_chunks_respect_max_tokens_and_keep_all_words(pack):
    tok = WordTokenizer()
    texts = DocumentChunker(tok, pack=pack).chunk_texts(_doc())
    assert all(tok.count_tokens(t) <= tok.max_tokens for t in texts)
    joined = " ".join(texts)
    assert "word0" in joined and "word99" in joined


def test_pack_joins_small_neighbours():
    tok = WordTokenizer()
    loose = DocumentChunker(tok, pack=False).chunk_texts(_doc())
    packed = DocumentChunker(tok, pack=True).chunk_texts(_doc())
    assert len(packed) < len(loose)


def test_build_chunks_ids_and_metadata():
    chunks = DocumentChunker(WordTokenizer()).build_chunks(_doc(), source="report")
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert chunks[0].id == "report_chunk_0"
    assert chunks[0].metadata() == {"source": "report", "chunk_index": 0}


def test_empty_document_raises():
    with pytest.raises(ValueError, match="No text"):
        DocumentChunker(WordTokenizer()).build_chunks(DoclingDocument(name="x"), source="x")
