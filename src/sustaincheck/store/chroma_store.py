from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import chromadb
import numpy as np

from sustaincheck.schemas import Chunk, SearchResult

logger = logging.getLogger(__name__)


def _to_date(value: int | None) -> dt.date | None:
    return dt.datetime.strptime(str(value), "%Y%m%d").date() if value else None


def _to_pages(meta: Any) -> list[int]:
    return list(range(meta["page_start"], meta["page_end"] + 1)) if "page_start" in meta else []


class ChromaVectorStore:
    def __init__(self, path: Path, collection: str, distance: str = "cosine") -> None:
        path.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(path))
        self._collection = self._client.get_or_create_collection(
            name=collection, metadata={"hnsw:space": distance}
        )
        self.distance = distance

    def count(self) -> int:
        return self._collection.count()

    def get_ids(self, source: str) -> list[str]:
        return self._collection.get(where={"source": source}, include=[])["ids"]

    def get_records(self, source: str) -> dict[str, tuple[str, dict[str, Any]]]:
        got = self._collection.get(where={"source": source}, include=["documents", "metadatas"])
        docs, metas = got["documents"] or [], got["metadatas"] or []
        return {
            id_: (doc, dict(meta)) for id_, doc, meta in zip(got["ids"], docs, metas, strict=True)
        }

    def list_sources(self) -> list[str]:
        metadatas = self._collection.get(include=["metadatas"])["metadatas"] or []
        return sorted({m["source"] for m in metadatas if m and "source" in m})

    def get_embeddings(self, source: str) -> tuple[list[str], list[str], np.ndarray]:
        got = self._collection.get(where={"source": source}, include=["embeddings", "documents"])
        return got["ids"], got["documents"], np.asarray(got["embeddings"])

    def replace_source(self, chunks: Sequence[Chunk], embeddings: np.ndarray) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings must have the same length")
        sources = {c.source for c in chunks}
        if len(sources) != 1:
            raise ValueError(f"replace_source expects chunks from one source, got {sources}")
        source = sources.pop()

        # delete first so a shorter re-chunk leaves no stale chunks
        self.delete_source(source)
        self._collection.upsert(
            ids=[c.id for c in chunks],
            embeddings=np.asarray(embeddings).tolist(),
            documents=[c.text for c in chunks],
            metadatas=[c.metadata() for c in chunks],
        )
        logger.info("Stored %d entries for %s", len(chunks), source)

    def delete_source(self, source: str) -> None:
        if existing := self.get_ids(source):
            logger.info("Removing %d old entries for %s", len(existing), source)
            self._collection.delete(ids=existing)

    def query(
        self,
        embedding: np.ndarray,
        k: int = 5,
        source: str | None = None,
        ids: list[str] | None = None,
    ) -> list[SearchResult]:
        res = self._collection.query(
            query_embeddings=[np.asarray(embedding).tolist()],
            n_results=k,
            ids=ids,
            where={"source": source} if source else None,
            include=["documents", "metadatas", "distances"],
        )
        return [
            SearchResult(
                id=id_,
                text=text,
                source=meta["source"],
                chunk_index=meta["chunk_index"],
                score=self._to_similarity(dist),
                header=meta.get("header"),
                report_title=meta.get("report_title"),
                report_date=_to_date(meta.get("report_date")),
                pages=_to_pages(meta),
            )
            for id_, text, meta, dist in zip(
                res["ids"][0],
                res["documents"][0],
                res["metadatas"][0],
                res["distances"][0],
                strict=True,
            )
        ]

    def _to_similarity(self, distance: float) -> float:
        # chroma cosine distance = 1 - similarity
        return 1.0 - distance if self.distance == "cosine" else -distance
