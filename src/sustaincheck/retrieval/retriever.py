from __future__ import annotations

import numpy as np

from sustaincheck.interfaces import Embedder, Reranker, VectorStore
from sustaincheck.schemas import SearchResult, join_header, passage_id


class Retriever:
    def __init__(
        self,
        embedder: Embedder,
        store: VectorStore,
        top_k: int = 5,
        reranker: Reranker | None = None,
        candidates: int = 20,
        facts: VectorStore | None = None,
        fact_candidates: int = 10,
    ) -> None:
        self.embedder = embedder
        self.store = store
        self.top_k = top_k
        self.reranker = reranker
        self.candidates = candidates
        self.facts = facts
        self.fact_candidates = fact_candidates

    def search(
        self, query: str, k: int | None = None, source: str | None = None
    ) -> list[SearchResult]:
        k = k or self.top_k
        if self.reranker is None:
            return self.vector_search(query, k, source)

        vector = self._embed(query)
        results = self.store.query(vector, k=max(k, self.candidates), source=source)
        if not results:
            return []
        facts = (
            self.facts.query(vector, k=self.fact_candidates, source=source) if self.facts else []
        )
        # passages as embedded (header + body); facts bare, so a short query meets a short label
        texts = [join_header(r.header, r.text) for r in results] + [f.text for f in facts]
        scores = [float(s) for s in self.reranker.score(query, texts)]

        best = {r.id: s for r, s in zip(results, scores, strict=False)}
        for fact, score in zip(facts, scores[len(results) :], strict=True):
            pid = passage_id(fact.id)
            best[pid] = max(score, best.get(pid, score))
        # passages found only through a fact
        if missing := list(best.keys() - {r.id for r in results}):
            results += self.store.query(vector, k=len(missing), ids=missing)
        ranked = sorted(results, key=lambda r: best[r.id], reverse=True)
        return [r.model_copy(update={"rerank_score": best[r.id]}) for r in ranked[:k]]

    def vector_search(
        self, query: str, k: int | None = None, source: str | None = None
    ) -> list[SearchResult]:
        """Nearest chunks by cosine only, never reranked."""
        return self.store.query(self._embed(query), k=k or self.top_k, source=source)

    def _embed(self, query: str) -> np.ndarray:
        if not query or not query.strip():
            raise ValueError("query must be a non-empty string")
        return self.embedder.embed_query(query)
