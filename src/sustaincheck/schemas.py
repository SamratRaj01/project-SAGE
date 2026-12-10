from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# not %B: that follows the process locale, and the header is embedded and compared at ingest
MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


class ReportInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a misspelled reports.yaml key fails loudly

    source: str
    institution: str
    short_name: str | None = None
    title: str
    date: dt.date


class ChunkHeader(BaseModel):
    """Where a chunk comes from. Rendered above the chunk text when embedding (and reranking)."""

    report: ReportInfo
    section: list[str] = []
    pages: list[int] = []

    def render(self) -> str:
        r = self.report
        name = f"{r.institution} ({r.short_name})" if r.short_name else r.institution
        # month and year only: a number stamped on every chunk is noise when matching claim numbers
        line = f"{name} | {r.title} | {MONTHS[r.date.month - 1]} {r.date.year}"
        return f"{line}\n{' > '.join(self.section)}" if self.section else line

    def metadata(self) -> dict[str, str | int]:
        r = self.report
        meta: dict[str, str | int] = {
            "institution": r.institution,
            "report_title": r.title,
            # an int, because Chroma only compares numbers
            "report_date": int(f"{r.date:%Y%m%d}"),
            "header": self.render(),
        }
        if r.short_name:
            meta["short_name"] = r.short_name
        if self.pages:
            meta["page_start"], meta["page_end"] = min(self.pages), max(self.pages)
        if self.section:
            meta["section"] = " > ".join(self.section)
        return meta


def join_header(header: str | None, text: str) -> str:
    return f"{header}\n\n{text}" if header else text


class Chunk(BaseModel):
    id: str
    source: str
    chunk_index: int
    header: ChunkHeader
    text: str

    def search_text(self) -> str:
        return join_header(self.header.render(), self.text)

    def metadata(self) -> dict[str, str | int]:
        return {"source": self.source, "chunk_index": self.chunk_index, **self.header.metadata()}


class SearchResult(BaseModel):
    id: str
    text: str
    source: str
    chunk_index: int
    score: float  # cosine similarity to the query
    header: str | None = None
    rerank_score: float | None = None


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
    # report: the report's own wording; everyday: how people ask; claim: a draft-style statement
    kind: Literal["report", "everyday", "claim"] = "report"


class IngestResult(BaseModel):
    source: str
    num_chunks: int
    skipped: bool
