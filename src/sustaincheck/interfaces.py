from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

import numpy as np

from sustaincheck.schemas import Chunk, ReportInfo, SearchResult

if TYPE_CHECKING:
    from docling_core.types.doc import DoclingDocument

# Modules depend on these; only factory.py imports the concrete classes (D-019).


@runtime_checkable
class Chunker(Protocol):
    def build_chunks(self, doc: DoclingDocument, report: ReportInfo) -> list[Chunk]: ...


@runtime_checkable
class Embedder(Protocol):
    @property
    def dimension(self) -> int: ...

    def embed_documents(self, texts: list[str], show_progress: bool = False) -> np.ndarray: ...

    def embed_query(self, query: str) -> np.ndarray: ...


@runtime_checkable
class VectorStore(Protocol):
    def count(self) -> int: ...

    def list_sources(self) -> list[str]: ...

    def get_records(self, source: str) -> dict[str, tuple[str, dict[str, Any]]]: ...

    def get_embeddings(self, source: str) -> tuple[list[str], list[str], np.ndarray]: ...

    def replace_source(self, chunks: Sequence[Chunk], embeddings: np.ndarray) -> None: ...

    def query(
        self, embedding: np.ndarray, k: int = 5, source: str | None = None
    ) -> list[SearchResult]: ...


@runtime_checkable
class Reranker(Protocol):
    def score(self, query: str, texts: list[str]) -> np.ndarray: ...
