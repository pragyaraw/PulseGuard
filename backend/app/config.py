from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg2://pulseguard:pulseguard_dev@localhost:5432/pulseguard"
    redis_url: str = "redis://localhost:6379/0"

    default_merchant_id: str = "acme-commerce"
    default_merchant_name: str = "Acme Commerce"

    window_minutes: int = 5

    # See app/workers/celery_app.py for why this exists. False (default) for
    # docker-compose local dev, which runs a real Celery worker container.
    # True for the free single-service deployment path (Render web service),
    # set via the CELERY_EAGER env var.
    celery_eager: bool = False

    # LLM explainer config — all optional. If none are set, the deterministic
    # evidence-based explainer is used, which is required to work with no key.
    llm_provider: str = "none"  # "anthropic" | "openai" | "gemini" | "none"
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    gemini_api_key: str | None = None

    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Explicit override for where data/{raw,processed,demo} lives. Left unset
    # by default, which resolves to <project root>/data -- correct for local
    # dev, where backend/ is a subdirectory of the project root. Docker's
    # build context flattens backend/'s contents into /app, one level
    # shallower than local, so docker-compose.yml sets this explicitly to
    # /app/data (matching its volume mount) rather than relying on the same
    # parent-hop count to happen to work in both layouts.
    data_dir: str | None = None

    def resolved_data_dir(self) -> Path:
        if self.data_dir:
            return Path(self.data_dir)
        return Path(__file__).resolve().parent.parent.parent / "data"


@lru_cache
def get_settings() -> Settings:
    return Settings()
