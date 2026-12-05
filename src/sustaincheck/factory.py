from __future__ import annotations

from sustaincheck.config import Settings
from sustaincheck.embeddings.embedder import SentenceTransformerEmbedder
from sustaincheck.ingestion.chunker import DocumentChunker
from sustaincheck.interfaces import Chunker, Embedder, Reranker, VectorStore
from sustaincheck.reranking.cross_encoder import CrossEncoderReranker
from sustaincheck.retrieval.retriever import Retriever
from sustaincheck.store.chroma_store import ChromaVectorStore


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
    )
