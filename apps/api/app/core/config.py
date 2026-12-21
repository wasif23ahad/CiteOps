import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_LOCAL_DB_URL = "postgresql://citeops_app:citeops_app_dev_password@localhost:5433/citeops"
_DEFAULT_LOCAL_ADMIN_DB_URL = "postgresql://citeops:citeops_dev_password@localhost:5433/citeops"
_DEFAULT_LOCAL_REDIS_URL = "redis://localhost:6380/0"


def is_vercel_runtime() -> bool:
    """Return True when executing inside a Vercel Function / build runtime."""
    return bool(os.getenv("VERCEL"))


def resolve_fastembed_cache_dir() -> str | None:
    """Resolve a writable cache directory for ONNX models (uses `/tmp` on Vercel)."""
    explicit = os.getenv("FASTEMBED_CACHE_PATH", "").strip()
    if explicit:
        return explicit
    if is_vercel_runtime():
        return "/tmp/fastembed_cache"
    return None


def configure_serverless_cache_env(cache_dir: str | None = None) -> str | None:
    """Redirect FastEmbed, HuggingFace Hub, Xet, and XDG caches to a writable directory."""
    resolved = cache_dir if cache_dir is not None else resolve_fastembed_cache_dir()
    if not resolved:
        return None
    root = Path(resolved)
    hf_home = root / "huggingface"
    hub_cache = hf_home / "hub"
    xet_cache = hf_home / "xet"
    for directory in (root, hf_home, hub_cache, xet_cache):
        directory.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("FASTEMBED_CACHE_PATH", str(root))
    os.environ.setdefault("XDG_CACHE_HOME", str(root))
    os.environ.setdefault("HF_HOME", str(hf_home))
    os.environ.setdefault("HF_HUB_CACHE", str(hub_cache))
    os.environ.setdefault("HF_XET_CACHE", str(xet_cache))
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    return str(root)


def resolve_redis_op_timeout_seconds() -> float:
    """Allow extra headroom for Upstash TLS cold connects on Vercel while staying snappy locally."""
    return 1.5 if is_vercel_runtime() else 0.4


class Settings(BaseSettings):
    """Typed runtime configuration loaded from environment variables or `.env`."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Core application
    app_name: str = "CiteOps"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    api_v1_prefix: str = "/v1"
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Security / BFF proxy boundary
    citeops_internal_api_key: str = ""
    cors_origins: str = "http://localhost:3000"

    # Database (PostgreSQL 17 + pgvector >= 0.8.0)
    # Runtime uses non-BYPASSRLS `citeops_app` role; migrations use admin `citeops` role
    database_url: str = _DEFAULT_LOCAL_DB_URL
    database_admin_url: str = _DEFAULT_LOCAL_ADMIN_DB_URL
    db_pool_min_size: int = Field(default=2, ge=1, le=20)
    db_pool_max_size: int = Field(default=10, ge=2, le=50)

    # Redis & Semantic Cache
    redis_url: str = _DEFAULT_LOCAL_REDIS_URL
    semantic_cache_threshold: float = Field(default=0.95, ge=0.5, le=1.0)
    semantic_cache_max_entries: int = Field(default=500, ge=10, le=5000)
    cache_ttl_seconds: int = Field(default=86400, ge=60)

    # Rate Limiting
    rate_limit_tenant_rpm: int = Field(default=20, ge=1)
    rate_limit_global_llm_rpm: int = Field(default=12, ge=1)

    # LLM Routing (Free Tier Primary + Fallback + Local Privacy Mode)
    llm_provider: Literal["gemini", "ollama"] = "gemini"
    gemini_api_key: str = ""
    gemini_primary_model: str = "gemini-3.5-flash-lite"
    gemini_fallback_model: str = "gemini-3.8-flash"
    gemini_thinking_level: Literal["low", "medium", "high"] = "low"

    groq_api_key: str = ""
    groq_fallback_model: str = "openai/gpt-oss-120b"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen3:8b"

    # Embeddings
    embedding_provider: Literal["gemini", "fastembed"] = "gemini"
    embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = Field(default=768, ge=128, le=3072)

    # Cross-Encoder Reranker
    reranker_profile: Literal["light", "base"] = "light"
    rerank_candidate_count: int = Field(default=25, ge=5, le=50)
    min_rerank_score: float = Field(default=0.35, ge=0.0, le=1.0)

    # Langfuse / OpenTelemetry
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    @field_validator("cors_origins")
    @classmethod
    def normalize_cors(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def _resolve_platform_defaults(self) -> "Settings":
        """Auto-map Vercel Marketplace Neon/Upstash env vars, pool sizing, and prod guards."""
        self.citeops_internal_api_key = self.citeops_internal_api_key.strip()

        if self.app_env in ("production", "staging"):
            if (
                not self.citeops_internal_api_key
                or len(self.citeops_internal_api_key) < 24
                or self.citeops_internal_api_key == "dev-internal-key-change-me"
            ):
                raise ValueError(
                    "CITEOPS_INTERNAL_API_KEY must be set to a high-entropy secret (>= 24 chars) "
                    "in staging/production environments."
                )
            if "*" in self.cors_origin_list:
                raise ValueError("Wildcard '*' is not allowed in CORS_ORIGINS in production.")

        if "database_url" not in self.model_fields_set:
            postgres_url = os.getenv("POSTGRES_URL", "").strip()
            if postgres_url:
                self.database_url = postgres_url

        if "database_admin_url" not in self.model_fields_set:
            unpooled = (
                os.getenv("DATABASE_URL_UNPOOLED", "").strip()
                or os.getenv("POSTGRES_URL_NON_POOLING", "").strip()
            )
            if unpooled:
                self.database_admin_url = unpooled
            elif self.database_url != _DEFAULT_LOCAL_DB_URL:
                self.database_admin_url = self.database_url

        if "redis_url" not in self.model_fields_set:
            kv_url = os.getenv("KV_URL", "").strip()
            if kv_url:
                self.redis_url = kv_url

        if is_vercel_runtime():
            if "db_pool_min_size" not in self.model_fields_set:
                self.db_pool_min_size = 1
            if "db_pool_max_size" not in self.model_fields_set:
                self.db_pool_max_size = 5

        return self

    @property
    def fastembed_cache_dir(self) -> str | None:
        return resolve_fastembed_cache_dir()

    @property
    def cors_origin_list(self) -> list[str]:
        if not self.cors_origins:
            return []
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def reranker_model_name(self) -> str:
        if self.reranker_profile == "base":
            return "BAAI/bge-reranker-base"
        return "Xenova/ms-marco-MiniLM-L-6-v2"

    @property
    def active_llm_model(self) -> str:
        if self.llm_provider == "ollama":
            return f"ollama/{self.ollama_model}"
        return self.gemini_primary_model


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
