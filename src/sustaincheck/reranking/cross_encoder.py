from __future__ import annotations

import logging

import numpy as np

logger = logging.getLogger(__name__)


class CrossEncoderReranker:
    """Reads the query and a passage together and scores the match (0-1). Too slow for the whole
    library, so it only reorders the vector search's top candidates."""

    def __init__(
        self,
        model_name: str,
        device: str | None = None,
        batch_size: int = 16,
        max_length: int = 512,
    ) -> None:
        from sentence_transformers import CrossEncoder

        logger.info("Loading reranker %s...", model_name)
        self.model_name = model_name
        self.batch_size = batch_size
        self._model = CrossEncoder(model_name, device=device, max_length=max_length)
        logger.info("Reranker ready on %s", self._model.device)

    def score(self, query: str, texts: list[str]) -> np.ndarray:
        import torch

        if not texts:
            return np.zeros(0)
        scores = self._model.predict(
            [(query, t) for t in texts],
            batch_size=self.batch_size,
            # some models (MiniLM) return raw logits; sigmoid keeps every model on 0-1
            activation_fn=torch.nn.Sigmoid(),
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(scores, dtype=float)
