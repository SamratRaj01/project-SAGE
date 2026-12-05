from __future__ import annotations

from docling_core.transforms.chunker.hierarchical_chunker import DocChunk
from docling_core.transforms.chunker.hybrid_chunker import HybridChunker
from docling_core.transforms.chunker.tokenizer.base import BaseTokenizer
from docling_core.types.doc import DoclingDocument

from sustaincheck.schemas import Chunk, ChunkHeader, ReportInfo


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
        return [text for text, _ in self._pieces(doc)]

    def build_chunks(self, doc: DoclingDocument, report: ReportInfo) -> list[Chunk]:
        pieces = self._pieces(doc)
        if not pieces:
            raise ValueError(f"No text in {report.source}. Scanned PDF? Try enabling OCR.")
        return [
            Chunk(
                id=make_chunk_id(report.source, i),
                source=report.source,
                chunk_index=i,
                header=ChunkHeader(report=report, pages=pages),
                text=text,
            )
            for i, (text, pages) in enumerate(pieces)
        ]

    def _pieces(self, doc: DoclingDocument) -> list[tuple[str, list[int]]]:
        pieces: list[tuple[str, list[int]]] = []
        for c in self._chunker.chunk(doc):
            text = self._chunker.contextualize(c).strip()
            if not text:
                continue
            pages = (
                sorted({p.page_no for item in c.meta.doc_items for p in item.prov})
                if isinstance(c, DocChunk)
                else []
            )
            pieces.append((text, pages))
        return self._pack(pieces) if self.pack else pieces

    def _pack(self, pieces: list[tuple[str, list[int]]]) -> list[tuple[str, list[int]]]:
        limit = self.tokenizer.get_max_tokens()
        packed: list[tuple[str, list[int]]] = []
        current, pages = "", set[int]()
        for text, piece_pages in pieces:
            candidate = f"{current}\n\n{text}" if current else text
            if current and self.tokenizer.count_tokens(candidate) > limit:
                packed.append((current, sorted(pages)))
                current, pages = text, set(piece_pages)
            else:
                current, pages = candidate, pages | set(piece_pages)
        if current:
            packed.append((current, sorted(pages)))
        return packed
