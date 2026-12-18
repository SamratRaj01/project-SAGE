from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field, SecretStr, model_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_FILE = PROJECT_ROOT / "config" / "settings.yaml"
ENV_FILE = PROJECT_ROOT / ".env"


def _resolve(path: Path) -> Path:
    # relative to project root, so the CLI works from any cwd
    path = path.expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


class PathsConfig(BaseModel):
    raw_dir: Path = Path("data/raw")
    processed_dir: Path = Path("data/processed")
    vector_db_dir: Path = Path("data/vector_db")
    eval_questions: Path = Path("config/eval_questions.yaml")
    reports: Path = Path("config/reports.yaml")
    test_drafts: Path = Path("config/test_drafts.yaml")
    eval_unanswerable: Path = Path("config/eval_unanswerable.yaml")

    @model_validator(mode="after")
    def _make_absolute(self) -> PathsConfig:
        self.raw_dir = _resolve(self.raw_dir)
        self.processed_dir = _resolve(self.processed_dir)
        self.vector_db_dir = _resolve(self.vector_db_dir)
        self.eval_questions = _resolve(self.eval_questions)
        self.reports = _resolve(self.reports)
        self.test_drafts = _resolve(self.test_drafts)
        self.eval_unanswerable = _resolve(self.eval_unanswerable)
        return self


class IngestionConfig(BaseModel):
    force_rebuild: bool = False


class ChunkingConfig(BaseModel):
    max_tokens: int = Field(256, gt=0)
    tokenizer: str | None = None
    pack: bool = True


class EmbeddingConfig(BaseModel):
    model_name: str = "Qwen/Qwen3-Embedding-0.6B"
    batch_size: int = Field(16, gt=0)
    device: str | None = None
    query_prompt_name: str | None = "query"


class VectorStoreConfig(BaseModel):
    collection: str = "snhu_reports"
    distance: Literal["cosine", "l2", "ip"] = "cosine"


class RetrievalConfig(BaseModel):
    top_k: int = Field(5, gt=0)


class RerankingConfig(BaseModel):
    enabled: bool = True
    model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    candidates: int = Field(20, gt=0)
    device: str | None = None
    batch_size: int = Field(16, gt=0)


class FactsConfig(BaseModel):
    enabled: bool = True
    candidates: int = Field(10, gt=0)


class InstitutionConfig(BaseModel):
    name: str = "Southern New Hampshire University"
    short_name: str = "SNHU"


class LLMConfig(BaseModel):
    provider: str = "gemini"
    model: str = "gemini-3.5-flash-lite"
    api_key: SecretStr | None = None  # .env only; SecretStr keeps it out of `sustaincheck config`


class CheckingConfig(BaseModel):
    max_words: int = Field(5000, gt=0)
    max_claims: int = Field(50, gt=0)


class VerificationConfig(BaseModel):
    number_tolerance: float = Field(0.01, ge=0, lt=1)


class ApiConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = Field(8000, gt=0, lt=65536)


class LoggingConfig(BaseModel):
    level: str = "INFO"


class Settings(BaseSettings):
    """Priority: init args > env vars > .env > settings.yaml > defaults."""

    model_config = SettingsConfigDict(
        env_prefix="SUSTAINCHECK_",
        env_nested_delimiter="__",
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "local"
    paths: PathsConfig = PathsConfig()
    ingestion: IngestionConfig = IngestionConfig()
    chunking: ChunkingConfig = ChunkingConfig()
    embedding: EmbeddingConfig = EmbeddingConfig()
    vector_store: VectorStoreConfig = VectorStoreConfig()
    retrieval: RetrievalConfig = RetrievalConfig()
    reranking: RerankingConfig = RerankingConfig()
    facts: FactsConfig = FactsConfig()
    institution: InstitutionConfig = InstitutionConfig()
    llm: LLMConfig = LLMConfig()
    checking: CheckingConfig = CheckingConfig()
    verification: VerificationConfig = VerificationConfig()
    api: ApiConfig = ApiConfig()
    logging: LoggingConfig = LoggingConfig()

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        yaml_file = _resolve(Path(os.environ.get("SUSTAINCHECK_CONFIG_FILE", DEFAULT_CONFIG_FILE)))
        yaml_settings = YamlConfigSettingsSource(settings_cls, yaml_file=yaml_file)
        return (init_settings, env_settings, dotenv_settings, yaml_settings)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    # export .env so libraries reading their own vars (HF_TOKEN, API keys) see them
    load_dotenv(ENV_FILE, override=False)
    return Settings()


def without_reranking(settings: Settings) -> Settings:
    off = settings.reranking.model_copy(update={"enabled": False})
    return settings.model_copy(update={"reranking": off})


def without_facts(settings: Settings) -> Settings:
    off = settings.facts.model_copy(update={"enabled": False})
    return settings.model_copy(update={"facts": off})
