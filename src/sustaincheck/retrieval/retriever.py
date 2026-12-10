from __future__ import annotations

from sustaincheck.interfaces import Embedder, Reranker, VectorStore
from sustaincheck.schemas import SearchResult, join_header


class Retriever:
    def __init__(
        self,
        embedder: Embedder,
        store: VectorStore,
        top_k: int = 5,
        reranker: Reranker | None = None,
        candidates: int = 20,
    ) -> None:
        self.embedder = embedder
        self.store = store
        self.top_k = top_k
        self.reranker = reranker
        self.candidates = candidates

    def search(
        self, query: str, k: int | None = None, source: str | None = None
    ) -> list[SearchResult]:
        k = k or self.top_k
        if self.reranker is None:
            return self.vector_search(query, k, source)

        results = self.vector_search(query, max(k, self.candidates), source)
        if not results:
            return []
        # the reranker reads the same header + body text that was embedded
        scores = self.reranker.score(query, [join_header(r.header, r.text) for r in results])
        ranked = sorted(zip(scores, results, strict=True), key=lambda p: p[0], reverse=True)
        return [r.model_copy(update={"rerank_score": float(s)}) for s, r in ranked[:k]]

    def vector_search(
        self, query: str, k: int | None = None, source: str | None = None
    ) -> list[SearchResult]:
        """Nearest chunks by cosine only, never reranked."""
        if not query or not query.strip():
            raise ValueError("query must be a non-empty string")
        return self.store.query(self.embedder.embed_query(query), k=k or self.top_k, source=source)
