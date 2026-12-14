from __future__ import annotations

import datetime as dt
import hashlib
from collections.abc import Callable
from typing import Any

import numpy as np
import pytest
from docling_core.transforms.chunker.tokenizer.base import BaseTokenizer
from docling_core.types.doc import BoundingBox, DocItemLabel, DoclingDocument, ProvenanceItem

from sustaincheck.retrieval.retriever import Retriever
from sustaincheck.schemas import Chunk, ChunkHeader, ReportInfo
from sustaincheck.store.chroma_store import ChromaVectorStore


class FakeEmbedder:
    """Same text -> same unit vector. Avoids loading the real model in tests."""

    dimension = 16

    def _vec(self, text: str) -> np.ndarray:
        seed = int.from_bytes(hashlib.sha256(text.encode()).digest()[:4], "little")
        v = np.random.default_rng(seed).normal(size=self.dimension)
        return v / np.linalg.norm(v)

    def embed_documents(self, texts: list[str], show_progress: bool = False) -> np.ndarray:
        return np.stack([self._vec(t) for t in texts])

    def embed_query(self, query: str) -> np.ndarray:
        return self._vec(query)


@pytest.fixture
def fake_embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def store(tmp_path) -> ChromaVectorStore:
    return ChromaVectorStore(tmp_path / "db", collection="test")


@pytest.fixture
def retriever(fake_embedder, store) -> Retriever:
    return Retriever(fake_embedder, store, top_k=3)


@pytest.fixture
def report_info() -> ReportInfo:
    return ReportInfo(
        source="r",
        institution="Southern New Hampshire University",
        short_name="SNHU",
        title="STARS Report",
        date=dt.date(2026, 2, 26),
    )


@pytest.fixture
def make_chunks(report_info) -> Callable[[str, list[str]], list[Chunk]]:
    def make(source: str, texts: list[str]) -> list[Chunk]:
        header = ChunkHeader(report=report_info.model_copy(update={"source": source}))
        return [
            Chunk(id=f"{source}_chunk_{i}", source=source, chunk_index=i, header=header, text=t)
            for i, t in enumerate(texts)
        ]

    return make


class WordTokenizer(BaseTokenizer):
    """One token per word, so tests need no model download."""

    max_tokens: int = 40

    def count_tokens(self, text: str) -> int:
        return len(text.split())

    def get_max_tokens(self) -> int:
        return self.max_tokens

    def get_tokenizer(self) -> Any:
        return self.count_tokens


@pytest.fixture
def word_tokenizer() -> WordTokenizer:
    return WordTokenizer()


@pytest.fixture
def sample_doc() -> DoclingDocument:
    doc = DoclingDocument(name="report")
    for page in (1, 2):
        doc.add_page(page_no=page, size={"width": 100, "height": 100})

    def on(page: int, text: str) -> ProvenanceItem:
        box = BoundingBox(l=0, t=0, r=1, b=1)
        return ProvenanceItem(page_no=page, bbox=box, charspan=(0, len(text)))

    def heading(page: int, text: str) -> None:
        doc.add_heading(text, prov=on(page, text))

    def body(page: int, text: str) -> None:
        doc.add_text(label=DocItemLabel.TEXT, text=text, prov=on(page, text))

    heading(1, "Date Submitted: Feb. 26, 2026 Rating: Silver Score: 53.98")
    heading(1, "Energy")
    heading(1, "Total electricity consumption:")
    body(1, "12,886.625")
    heading(2, "Total stationary fuel consumption:")
    body(2, "14,365.72")
    heading(2, "Narrative")
    body(2, " ".join(f"word{i}" for i in range(100)))
    return doc


class FakeReranker:
    """Longer text scores higher, independent of vector order. Records what it was given."""

    def __init__(self) -> None:
        self.seen: list[list[str]] = []

    def score(self, query: str, texts: list[str]) -> np.ndarray:
        self.seen.append(texts)
        return np.array([float(len(t)) for t in texts])


@pytest.fixture
def fake_reranker() -> FakeReranker:
    return FakeReranker()


class ScriptedLLM:
    """Returns the claims it is given and records the prompts."""

    model = "scripted"

    def __init__(self, *claims):
        self.claims = [{"text": t, "quote": q, "type": "number"} for t, q in claims]
        self.system = self.user = ""

    def complete(self, *, system, user, schema):
        self.system, self.user = system, user
        return schema.model_validate({"claims": self.claims})


@pytest.fixture
def scripted_llm() -> type[ScriptedLLM]:
    return ScriptedLLM
