from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg2://pulseguard:pulseguard_dev@localhost:5432/pulseguard"
    redis_url: str = "redis://localhost:6379/0"

    default_merchant_id: str = "acme-commerce"
    default_merchant_name: str = "Acme Commerce"

    window_minutes: int = 5

    # LLM explainer config — all optional. If none are set, the deterministic
    # evidence-based explainer is used, which is required to work with no key.
    llm_provider: str = "none"  # "anthropic" | "openai" | "gemini" | "none"
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    gemini_api_key: str | None = None

    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
