from __future__ import annotations

from sustaincheck.embeddings.embedder import Embedder
from sustaincheck.schemas import SearchResult
from sustaincheck.store.chroma_store import ChromaVectorStore


class Retriever:
    def __init__(self, embedder: Embedder, store: ChromaVectorStore, top_k: int = 5) -> None:
        self.embedder = embedder
        self.store = store
        self.top_k = top_k

    def search(
        self, query: str, k: int | None = None, source: str | None = None
    ) -> list[SearchResult]:
        if not query or not query.strip():
            raise ValueError("query must be a non-empty string")
        vector = self.embedder.embed_query(query)
        return self.store.query(vector, k=k or self.top_k, source=source)
