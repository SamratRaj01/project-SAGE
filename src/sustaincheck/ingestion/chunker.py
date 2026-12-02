from __future__ import annotations

from docling_core.transforms.chunker.hybrid_chunker import HybridChunker
from docling_core.transforms.chunker.tokenizer.base import BaseTokenizer
from docling_core.types.doc import DoclingDocument

from sustaincheck.schemas import Chunk


def make_chunk_id(source: str, index: int) -> str:
    return f"{source}_chunk_{index}"


class DocumentChunker:
    """Structure-aware chunks from a DoclingDocument (Docling HybridChunker).

    Each chunk is contextualised: its heading is prepended, so the embedded text says what the
    value under it is. With `pack`, consecutive small chunks are joined up to the token limit;
    STARS marks almost every field label as a heading, which otherwise gives many tiny chunks.
    """

    def __init__(self, tokenizer: BaseTokenizer, pack: bool = True) -> None:
        self.tokenizer = tokenizer
        self.pack = pack
        # without always_emit_headings, a heading followed directly by another heading is
        # dropped; in STARS that loses the cover line (date, rating, score) and more
        self._chunker = HybridChunker(
            tokenizer=tokenizer, merge_peers=True, always_emit_headings=True
        )

    def chunk_texts(self, doc: DoclingDocument) -> list[str]:
        texts = [self._chunker.contextualize(c) for c in self._chunker.chunk(doc)]
        texts = [t.strip() for t in texts if t.strip()]
        return self._pack(texts) if self.pack else texts

    def build_chunks(self, doc: DoclingDocument, source: str) -> list[Chunk]:
        texts = self.chunk_texts(doc)
        if not texts:
            raise ValueError(f"No text in {source}. Scanned PDF? Try enabling OCR.")
        return [
            Chunk(id=make_chunk_id(source, i), text=t, source=source, chunk_index=i)
            for i, t in enumerate(texts)
        ]

    def _pack(self, texts: list[str]) -> list[str]:
        limit = self.tokenizer.get_max_tokens()
        packed: list[str] = []
        current = ""
        for text in texts:
            candidate = f"{current}\n\n{text}" if current else text
            if current and self.tokenizer.count_tokens(candidate) > limit:
                packed.append(current)
                current = text
            else:
                current = candidate
        if current:
            packed.append(current)
        return packed
