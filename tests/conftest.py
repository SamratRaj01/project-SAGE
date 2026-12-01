from __future__ import annotations

import hashlib

import numpy as np
import pytest

from sustaincheck.retrieval.retriever import Retriever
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
