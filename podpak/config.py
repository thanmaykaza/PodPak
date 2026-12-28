"""Configuration loaded from environment variables (prefix RAG_) or a .env file."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RAG_", env_file=".env", extra="ignore")

    # Storage
    data_dir: Path = Path("data/corpus")
    index_dir: Path = Path("index")

    # Chunking (sizes are in whitespace-delimited tokens, a stable proxy for model tokens)
    chunk_size: int = Field(120, ge=50, le=2000)
    chunk_overlap: int = Field(25, ge=0, le=500)

    # Retrieval
    top_k_vector: int = Field(20, ge=1, le=200)
    top_k_bm25: int = Field(20, ge=1, le=200)
    rrf_k: int = Field(60, ge=1)
    top_k_rerank: int = Field(5, ge=1, le=50)
    retrieval_mode: str = Field("hybrid_rerank", pattern="^(bm25|vector|hybrid|hybrid_rerank)$")

    # Providers ("local" runs fully offline; "openai"/"anthropic" need API keys)
    embedding_provider: str = Field("local", pattern="^(local|openai)$")
    llm_provider: str = Field("extractive", pattern="^(extractive|openai|anthropic)$")
    embedding_dim: int = Field(256, ge=16, le=4096)
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    openai_embedding_model: str = "text-embedding-3-small"
    openai_chat_model: str = "gpt-4o-mini"
    anthropic_model: str = "claude-3-5-haiku-latest"
    llm_timeout_s: float = 30.0

    # Answering
    min_evidence_score: float = Field(0.35, ge=0.0, le=1.0)
    max_answer_sentences: int = Field(3, ge=1, le=10)

    # API hardening
    max_query_chars: int = Field(500, ge=10, le=5000)
    max_upload_bytes: int = Field(5_000_000, ge=1_000)
    rate_limit_per_minute: int = Field(60, ge=1)
    cache_ttl_s: int = Field(300, ge=0)
    cache_max_entries: int = Field(512, ge=1)
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
