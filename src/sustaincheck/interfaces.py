from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, TypeVar, runtime_checkable

import numpy as np
from pydantic import BaseModel

from sustaincheck.schemas import Chunk, ReportInfo, SearchResult

if TYPE_CHECKING:
    from docling_core.types.doc import DoclingDocument

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """An LLM call failed; the message is for the user. Never the same as "no source found"."""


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

    def delete_source(self, source: str) -> None: ...

    def query(
        self,
        embedding: np.ndarray,
        k: int = 5,
        source: str | None = None,
        ids: list[str] | None = None,
    ) -> list[SearchResult]: ...


@runtime_checkable
class Reranker(Protocol):
    def score(self, query: str, texts: list[str]) -> np.ndarray: ...


@runtime_checkable
class LLMClient(Protocol):
    @property
    def model(self) -> str: ...

    def complete(self, *, system: str, user: str, schema: type[T]) -> T:
        """One call, no tools. Returns output already validated against the schema."""
        ...
