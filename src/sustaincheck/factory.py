from __future__ import annotations

from sustaincheck.claims.extractor import ClaimExtractor
from sustaincheck.config import Settings
from sustaincheck.embeddings.embedder import SentenceTransformerEmbedder
from sustaincheck.ingestion.chunker import DocumentChunker
from sustaincheck.interfaces import Chunker, Embedder, LLMClient, Reranker, VectorStore
from sustaincheck.llm.gemini import GeminiLLM
from sustaincheck.qa.answerer import ReportAnswerer
from sustaincheck.reranking.cross_encoder import CrossEncoderReranker
from sustaincheck.retrieval.retriever import Retriever
from sustaincheck.store.chroma_store import ChromaVectorStore
from sustaincheck.verification.verifier import ClaimVerifier


def build_chunker(settings: Settings) -> Chunker:
    from docling_core.transforms.chunker.tokenizer.huggingface import HuggingFaceTokenizer

    cfg = settings.chunking
    tokenizer = HuggingFaceTokenizer.from_pretrained(
        cfg.tokenizer or settings.embedding.model_name, max_tokens=cfg.max_tokens
    )
    return DocumentChunker(tokenizer, pack=cfg.pack)


def build_embedder(settings: Settings) -> Embedder:
    cfg = settings.embedding
    return SentenceTransformerEmbedder(
        model_name=cfg.model_name,
        device=cfg.device,
        batch_size=cfg.batch_size,
        query_prompt_name=cfg.query_prompt_name,
    )


def build_store(settings: Settings) -> VectorStore:
    return ChromaVectorStore(
        path=settings.paths.vector_db_dir,
        collection=settings.vector_store.collection,
        distance=settings.vector_store.distance,
    )


def build_fact_store(settings: Settings) -> VectorStore:
    return ChromaVectorStore(
        path=settings.paths.vector_db_dir,
        collection=f"{settings.vector_store.collection}_facts",
        distance=settings.vector_store.distance,
    )


def build_reranker(settings: Settings) -> Reranker | None:
    cfg = settings.reranking
    if not cfg.enabled:
        return None
    return CrossEncoderReranker(
        model_name=cfg.model_name, device=cfg.device, batch_size=cfg.batch_size
    )


def build_retriever(
    settings: Settings,
    embedder: Embedder | None = None,
    store: VectorStore | None = None,
    reranker: Reranker | None = None,
) -> Retriever:
    return Retriever(
        embedder=embedder or build_embedder(settings),
        store=store or build_store(settings),
        top_k=settings.retrieval.top_k,
        reranker=reranker or build_reranker(settings),
        candidates=settings.reranking.candidates,
        facts=build_fact_store(settings) if settings.facts.enabled else None,
        fact_candidates=settings.facts.candidates,
    )


def build_llm(settings: Settings) -> LLMClient:
    cfg = settings.llm
    if cfg.provider != "gemini":
        raise ValueError(f"Unknown llm.provider '{cfg.provider}'. Available: gemini")
    if cfg.api_key is None or not cfg.api_key.get_secret_value():
        raise ValueError("No Gemini API key. Set SUSTAINCHECK_LLM__API_KEY in .env.")
    return GeminiLLM(cfg.model, cfg.api_key.get_secret_value())


def build_extractor(settings: Settings, llm: LLMClient | None = None) -> ClaimExtractor:
    return ClaimExtractor(
        llm or build_llm(settings), settings.institution, settings.checking.max_claims
    )


def build_verifier(
    settings: Settings, llm: LLMClient | None = None, retriever: Retriever | None = None
) -> ClaimVerifier:
    return ClaimVerifier(
        llm or build_llm(settings),
        retriever or build_retriever(settings),
        settings.institution,
        settings.verification.number_tolerance,
    )


def build_answerer(
    settings: Settings, llm: LLMClient | None = None, retriever: Retriever | None = None
) -> ReportAnswerer:
    return ReportAnswerer(
        llm or build_llm(settings),
        retriever or build_retriever(settings),
        settings.institution,
        settings.verification.number_tolerance,
    )
