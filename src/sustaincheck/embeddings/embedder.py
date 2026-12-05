from __future__ import annotations

import logging

import numpy as np

logger = logging.getLogger(__name__)


class SentenceTransformerEmbedder:
    """Qwen3-Embedding is asymmetric: queries need the "query" prompt, documents don't.
    Always use embed_documents for chunks and embed_query for searches."""

    def __init__(
        self,
        model_name: str,
        device: str | None = None,
        batch_size: int = 16,
        query_prompt_name: str | None = "query",
    ) -> None:
        from sentence_transformers import SentenceTransformer

        logger.info("Loading embedding model %s...", model_name)
        self.model_name = model_name
        self.batch_size = batch_size
        self.query_prompt_name = query_prompt_name
        self._model = SentenceTransformer(model_name, device=device)
        logger.info("Embedding model ready on %s (dim %d)", self._model.device, self.dimension)

    @property
    def dimension(self) -> int:
        # renamed in newer sentence-transformers
        get_dim = getattr(self._model, "get_embedding_dimension", None)
        if get_dim is None:
            get_dim = self._model.get_sentence_embedding_dimension
        return int(get_dim())

    def embed_documents(self, texts: list[str], show_progress: bool = False) -> np.ndarray:
        vectors = self._model.encode(
            texts,
            batch_size=self.batch_size,
            normalize_embeddings=True,
            show_progress_bar=show_progress,
        )
        if len(vectors) != len(texts):
            raise RuntimeError("Embedding count does not match input count")
        return vectors

    def embed_query(self, query: str) -> np.ndarray:
        kwargs = {"prompt_name": self.query_prompt_name} if self.query_prompt_name else {}
        return self._model.encode([query], normalize_embeddings=True, **kwargs)[0]
