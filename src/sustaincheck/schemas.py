from __future__ import annotations

from pydantic import BaseModel


class Chunk(BaseModel):
    id: str
    text: str
    source: str
    chunk_index: int

    def metadata(self) -> dict[str, str | int]:
        return {"source": self.source, "chunk_index": self.chunk_index}


class SearchResult(BaseModel):
    id: str
    text: str
    source: str
    chunk_index: int
    score: float


class IngestResult(BaseModel):
    source: str
    num_chunks: int
    skipped: bool
