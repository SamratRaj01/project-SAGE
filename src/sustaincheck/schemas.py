from __future__ import annotations

from pydantic import BaseModel, Field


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


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    k: int | None = Field(None, gt=0, le=50)
    source: str | None = None


class HealthResponse(BaseModel):
    status: str = "ok"
    chunks: int
    sources: list[str]


class KnownAnswer(BaseModel):
    question: str
    answer: str


class IngestResult(BaseModel):
    source: str
    num_chunks: int
    skipped: bool
