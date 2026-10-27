"""Application configuration management using pydantic-settings."""

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration parameters for AegisQuery."""

    app_env: str = "dev"
    app_name: str = "AegisQuery"
    debug: bool = True

    # Security & Auth
    jwt_secret: str = "supersecretaegisquerysecretkey1234567890"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    # LLM Settings
    llm_provider: str = "mock"  # Options: mock, hf_inference, gemini, openai
    llm_model: str = "meta-llama/Meta-Llama-3-8B-Instruct"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 512
    llm_timeout_s: int = 30
    hf_token: Optional[str] = None
    gemini_api_key: Optional[str] = None

    # Database
    db_url: str = "postgresql+psycopg2://postgres:aegisquery@localhost:5432/aegisquery"
    db_readonly_url: str = (
        "postgresql+psycopg2://aegis_readonly:aegis_readonly@localhost:5432/aegisquery"
    )
    sqlite_fallback_url: str = "sqlite:///./data/aegisquery.db"

    # Embeddings & Vector
    embed_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    top_k: int = 5

    # Governance & Guardrails
    classifier_path: str = "models/intent_clf.joblib"
    policies_path: str = "config/policies.yaml"
    block_threshold: float = 0.60
    sql_row_limit: int = 100
    sql_timeout_s: int = 5
    rate_limit_per_min: int = 30
    max_upload_mb: int = 10

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache()
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
