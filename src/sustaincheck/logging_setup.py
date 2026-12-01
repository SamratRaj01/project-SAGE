from __future__ import annotations

import logging

LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
NOISY_LOGGERS = (
    "httpx",
    "httpx2",
    "huggingface_hub",
    "urllib3",
    "chromadb",
    "docling",
    "sentence_transformers",
    "RapidOCR",
)


def setup_logging(level: str = "INFO") -> None:
    logging.basicConfig(level=level.upper(), format=LOG_FORMAT, datefmt="%H:%M:%S", force=True)
    for name in NOISY_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
