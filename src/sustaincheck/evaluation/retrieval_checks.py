from __future__ import annotations

import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import get_args

import numpy as np
import yaml

from sustaincheck.retrieval.retriever import Retriever
from sustaincheck.schemas import KnownAnswer


@dataclass
class SanityReport:
    num_vectors: int
    dimension: int
    mean_pairwise_cosine: float
    max_pairwise_cosine: float
    warnings: list[str]


def sanity_check(retriever: Retriever, source: str) -> SanityReport:
    _, _, vecs = retriever.store.get_embeddings(source)
    if len(vecs) == 0:
        raise RuntimeError(f"No vectors stored for {source}. Run `sustaincheck ingest` first.")
    expected_dim = retriever.embedder.dimension
    if vecs.shape[1] != expected_dim:
        raise RuntimeError(f"Bad dimension {vecs.shape[1]}, model gives {expected_dim}")
    if np.isnan(vecs).any():
        raise RuntimeError("NaNs in stored embeddings")
    norms = np.linalg.norm(vecs, axis=1)
    # fp16/bf16 models give norms like 0.998-1.004
    if not np.allclose(norms, 1.0, atol=1e-2):
        raise RuntimeError(f"Vectors not normalised (min {norms.min():.3f}, max {norms.max():.3f})")

    warnings: list[str] = []
    mean_sim = max_sim = 0.0
    if len(vecs) > 1:
        sim = vecs @ vecs.T
        off_diag = sim[~np.eye(len(vecs), dtype=bool)]
        mean_sim, max_sim = float(off_diag.mean()), float(off_diag.max())
        if mean_sim > 0.95:
            warnings.append("Chunks are almost identical to each other; check the input text.")
    return SanityReport(len(vecs), vecs.shape[1], mean_sim, max_sim, warnings)


@dataclass
class SelfRetrievalReport:
    sample_size: int
    top1: float
    top3: float


def self_retrieval(
    retriever: Retriever, source: str, sample_size: int = 20, seed: int = 0, words: int = 30
) -> SelfRetrievalReport:
    """A snippet from chunk N should retrieve chunk N. Expect top-3 near 100% at 30 words."""
    ids, texts, _ = retriever.store.get_embeddings(source)
    rng = random.Random(seed)
    sample = rng.sample(range(len(ids)), k=min(sample_size, len(ids)))
    top1 = top3 = 0
    for i in sample:
        body = texts[i].split()
        start = max(0, len(body) // 2 - words // 2)
        probe = " ".join(body[start : start + words])
        hit_ids = [r.id for r in retriever.search(probe, k=3, source=source)]
        top1 += hit_ids[0] == ids[i]
        top3 += ids[i] in hit_ids
    n = len(sample)
    return SelfRetrievalReport(n, top1 / n, top3 / n)


@dataclass
class RelevanceGapReport:
    relevant_query: str
    unrelated_query: str
    relevant_score: float
    unrelated_score: float

    @property
    def gap(self) -> float:
        return self.relevant_score - self.unrelated_score


def relevance_gap(
    retriever: Retriever,
    source: str,
    relevant_query: str = "What STARS rating and score did SNHU receive?",
    unrelated_query: str = "How do I bake sourdough bread at home?",
) -> RelevanceGapReport:
    # cosine only: the reranker's top pick may not be the closest vector
    rel = retriever.vector_search(relevant_query, k=1, source=source)[0].score
    unr = retriever.vector_search(unrelated_query, k=1, source=source)[0].score
    return RelevanceGapReport(relevant_query, unrelated_query, rel, unr)


def load_known_answers(path: Path) -> dict[str, list[KnownAnswer]]:
    if not path.exists():
        return {}
    raw = yaml.safe_load(path.read_text()) or {}
    return {src: [KnownAnswer(**qa) for qa in items] for src, items in raw.items()}


@dataclass
class KnownAnswerReport:
    total: int
    hit_at: dict[int, float]
    mrr: float
    misses: list[KnownAnswer]


def known_answers(
    retriever: Retriever, source: str, items: list[KnownAnswer], k: int = 5
) -> KnownAnswerReport:
    """Hit = the answer value appears verbatim in a retrieved chunk."""
    ranks: list[int | None] = []
    for qa in items:
        results = retriever.search(qa.question, k=k, source=source)
        ranks.append(next((i + 1 for i, r in enumerate(results) if qa.answer in r.text), None))
    n = len(items)
    hit_at = {c: sum(r is not None and r <= c for r in ranks) / n for c in (1, 3, k)}
    mrr = sum(1 / r for r in ranks if r) / n
    misses = [qa for qa, r in zip(items, ranks, strict=True) if r is None]
    return KnownAnswerReport(n, hit_at, mrr, misses)


def known_answers_by_kind(
    retriever: Retriever, source: str, items: list[KnownAnswer], k: int = 5
) -> dict[str, KnownAnswerReport]:
    reports = {"all": known_answers(retriever, source, items, k)}
    for kind in get_args(KnownAnswer.model_fields["kind"].annotation):
        if group := [qa for qa in items if qa.kind == kind]:
            reports[kind] = known_answers(retriever, source, group, k)
    return reports


@dataclass
class SpeedReport:
    median: float
    p95: float


def search_speed(retriever: Retriever, queries: list[str]) -> SpeedReport:
    """Seconds per search, embedding the query included."""
    retriever.search(queries[0])  # warm-up
    times = []
    for q in queries:
        start = time.perf_counter()
        retriever.search(q)
        times.append(time.perf_counter() - start)
    return SpeedReport(float(np.median(times)), float(np.percentile(times, 95)))
