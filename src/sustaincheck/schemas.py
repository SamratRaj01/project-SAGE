from __future__ import annotations

import datetime as dt
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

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


def fact_id(chunk_id: str, index: int) -> str:
    return f"{chunk_id}_fact_{index}"


def passage_id(fact_id: str) -> str:
    return fact_id.rsplit("_fact_", 1)[0]


class SearchResult(BaseModel):
    id: str
    text: str
    source: str
    chunk_index: int
    score: float  # cosine similarity to the query
    header: str | None = None
    rerank_score: float | None = None  # the passage's or its best fact's, whichever is higher
    report_title: str | None = None
    report_date: dt.date | None = None
    pages: list[int] = []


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
    # report: the report's own wording; everyday: how people ask; claim: a draft-style statement;
    # short: a few words; sloppy: typos and loose wording; text: the answer is prose
    kind: Literal["report", "everyday", "claim", "short", "sloppy", "text"] = "report"


class IngestResult(BaseModel):
    source: str
    num_chunks: int
    num_facts: int
    skipped: bool


ClaimType = Literal["number", "date", "rating", "achievement"]
Verdict = Literal["holds_up", "needs_a_fix", "no_source_found"]
FixReason = Literal["outdated", "rounded_up", "overstated", "incorrect"]


class TextSpan(BaseModel):
    text: str
    start: int  # offsets into the cleaned draft
    end: int


class Evidence(BaseModel):
    chunk_id: str
    source: str
    report_title: str
    report_date: dt.date
    pages: list[int] = []
    quote: str
    passage: str


class ClaimVerdict(BaseModel):
    verdict: Verdict
    reason: FixReason | None = None
    explanation: str = ""
    evidence: list[Evidence] = []
    rewrite: str | None = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if bool(self.evidence) == (self.verdict == "no_source_found"):
            raise ValueError(f"{self.verdict}: evidence missing or not allowed")
        if bool(self.reason) != (self.verdict == "needs_a_fix"):
            raise ValueError(f"{self.verdict}: reason missing or not allowed")
        # needs_a_fix may lack a rewrite: code rejects one with a number not in the evidence
        if self.rewrite is not None and self.verdict != "needs_a_fix":
            raise ValueError(f"{self.verdict}: rewrite not allowed")
        return self


class Claim(BaseModel):
    id: str
    text: str  # stands alone ("we" resolved to the institution); used as the search query
    quote: str  # the draft's exact words
    start: int
    end: int
    type: ClaimType
    result: ClaimVerdict | None = None  # None until the claim has been checked


class CheckResult(BaseModel):
    """What the app returns. Removing, renaming or redefining a field raises schema_version."""

    schema_version: Literal["1.0"] = "1.0"
    draft_hash: str
    model: str
    checked_at: dt.datetime
    claims: list[Claim] = []
    not_checked: list[TextSpan] = []


class CheckRequest(BaseModel):
    # a ceiling for text with no spaces; the real limit is checking.max_words
    text: str = Field(max_length=100_000)


class Answer(BaseModel):
    """What the app returns for a question. Removing, renaming or redefining a field raises
    schema_version."""

    schema_version: Literal["1.0"] = "1.0"
    question: str
    model: str
    answered_at: dt.datetime
    found: bool
    text: str
    evidence: list[Evidence] = []

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.found != bool(self.evidence):
            raise ValueError("an answer has evidence exactly when it was found")
        return self


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def _not_blank(self) -> Self:
        if not self.question.strip():
            raise ValueError("the question is empty")
        return self


class Citation(BaseModel):
    passage: str
    quote: str


class AnswerDraft(BaseModel):
    """What the LLM returns for a question. Free to change with the prompt; fields are in the
    order it should reason."""

    citations: list[Citation]
    answer: str
    found: bool


class ExtractedClaim(BaseModel):
    """What the LLM returns for one claim. Free to change with the prompt."""

    text: str = Field(description="The claim as a sentence that makes sense on its own")
    quote: str = Field(description="The exact words from the draft")
    type: ClaimType


class ExtractedClaims(BaseModel):
    claims: list[ExtractedClaim]


class NumberPair(BaseModel):
    claim: str
    report: str


class VerdictDraft(BaseModel):
    """What the LLM returns for one claim's check. Fields are in the order it should reason."""

    passage: str | None
    quote: str | None
    numbers: list[NumberPair]
    explanation: str
    verdict: Verdict
    reason: FixReason | None
    rewrite: str | None
