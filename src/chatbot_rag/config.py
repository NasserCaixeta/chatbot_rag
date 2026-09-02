from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="RAG_",
        extra="ignore",
    )

    environment: str = "local"
    database_url: str = "postgresql+asyncpg://rag:rag@postgres:5432/rag"
    redis_broker_url: str = "redis://redis:6379/0"
    redis_cache_url: str = "redis://redis:6379/1"
    qdrant_url: str = "http://qdrant:6333"
    qdrant_collection: str = "ancient_greece"
    ollama_url: str = "http://ollama:11434"
    ollama_timeout_seconds: int = 90
    ollama_context_tokens: int = 4096
    ollama_max_output_tokens: int = 512
    ollama_deep_timeout_seconds: int = 150
    ollama_deep_context_tokens: int = 4096
    ollama_deep_max_output_tokens: int = 768
    llm_provider: str = "ollama"
    llm_model: str = "qwen2.5:3b"
    deep_llm_model: str = "qwen2.5:7b"
    embedding_model: str = "intfloat/multilingual-e5-base"
    external_llm_url: str | None = None
    external_llm_key: SecretStr | None = None
    external_llm_model: str | None = None
    jwt_secret: SecretStr = SecretStr("replace-this-local-secret-before-sharing")
    jwt_access_minutes: int = 15
    jwt_refresh_days: int = 7
    idempotency_ttl_seconds: int = 86_400
    upload_max_bytes: int = 25 * 1024 * 1024
    upload_dir: str = "/data/uploads"
    frontend_origin: str = "http://localhost:5173"
    allowed_hosts: str = "localhost,127.0.0.1,test,api"


@lru_cache
def get_settings() -> Settings:
    return Settings()
