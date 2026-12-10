import pytest
from docling_core.types.doc import DocItemLabel, DoclingDocument

from sustaincheck.ingestion.chunker import DocumentChunker


def test_heading_without_body_is_kept(word_tokenizer, sample_doc):
    text = "\n".join(DocumentChunker(word_tokenizer, pack=False).chunk_texts(sample_doc))
    assert "Feb. 26, 2026" in text


def test_value_is_embedded_with_its_heading(word_tokenizer, sample_doc):
    texts = DocumentChunker(word_tokenizer, pack=False).chunk_texts(sample_doc)
    assert any("Total electricity consumption:" in t and "12,886.625" in t for t in texts)


@pytest.mark.parametrize("pack", [False, True])
def test_chunks_respect_max_tokens_and_keep_all_words(pack, word_tokenizer, sample_doc):
    tok = word_tokenizer
    texts = DocumentChunker(tok, pack=pack).chunk_texts(sample_doc)
    assert all(tok.count_tokens(t) <= tok.max_tokens for t in texts)
    joined = " ".join(texts)
    assert "word0" in joined and "word99" in joined


def test_pack_joins_small_neighbours(word_tokenizer, sample_doc):
    loose = DocumentChunker(word_tokenizer, pack=False).chunk_texts(sample_doc)
    packed = DocumentChunker(word_tokenizer, pack=True).chunk_texts(sample_doc)
    assert len(packed) < len(loose)


def test_build_chunks_ids_and_metadata(word_tokenizer, sample_doc, report_info):
    chunks = DocumentChunker(word_tokenizer).build_chunks(sample_doc, report_info)
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert chunks[0].id == "r_chunk_0"
    assert all(c.header.report == report_info for c in chunks)
    assert chunks[0].metadata()["source"] == "r"


def test_empty_document_raises(word_tokenizer, report_info):
    with pytest.raises(ValueError, match="No text"):
        DocumentChunker(word_tokenizer).build_chunks(DoclingDocument(name="x"), report_info)


def test_pages_follow_chunks(word_tokenizer, sample_doc, report_info):
    chunks = DocumentChunker(word_tokenizer, pack=False).build_chunks(sample_doc, report_info)
    elec = next(c for c in chunks if "12,886.625" in c.text)
    assert elec.header.pages == [1]
    assert any(c.header.pages == [2] for c in chunks)


def test_packed_chunk_covers_union_of_pages(word_tokenizer, sample_doc, report_info):
    chunks = DocumentChunker(word_tokenizer, pack=True).build_chunks(sample_doc, report_info)
    assert any(c.header.pages == [1, 2] for c in chunks)


def test_no_provenance_means_no_pages(word_tokenizer, report_info):
    doc = DoclingDocument(name="x")
    doc.add_heading("Heading")
    doc.add_text(label=DocItemLabel.TEXT, text="body")
    chunks = DocumentChunker(word_tokenizer).build_chunks(doc, report_info)
    assert all(c.header.pages == [] for c in chunks)
