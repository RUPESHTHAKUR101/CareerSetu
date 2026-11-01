"""Settings, read from the environment (and the repo-root .env). No secret has a real default."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    database_url: str = "postgresql+psycopg://career_setu:career_setu_dev@localhost:5433/career_setu"
    test_database_url: str = ""
    redis_url: str = ""

    jwt_secret: str = ""
    access_token_minutes: int = 30
    refresh_token_days: int = 14

    llm_provider: str = "mock"          # gemini | anthropic | mock
    llm_api_key: str = ""
    llm_model_fast: str = ""
    llm_model_smart: str = ""
    llm_timeout_seconds: int = 60

    embeddings_backend: str = "e5"      # e5 | hash
    embeddings_model: str = "intfloat/multilingual-e5-base"

    xlit_url: str = ""

    cors_origins: str = "http://localhost:5173"
    ai_rate_limit_per_minute: int = 20
    max_upload_mb: int = 5

    var_dir: Path = BACKEND_DIR / "var"
    seed_demo_password: str = ""

    @property
    def effective_jwt_secret(self) -> str:
        # A missing secret is only tolerated for local runs; it is never a fixed string in the repo.
        if not self.jwt_secret:
            import secrets as _s
            if not hasattr(self, "_ephemeral_secret"):
                object.__setattr__(self, "_ephemeral_secret", _s.token_urlsafe(48))
            return self._ephemeral_secret  # type: ignore[attr-defined]
        return self.jwt_secret

    @property
    def llm_enabled(self) -> bool:
        return self.llm_provider in ("gemini", "anthropic") and bool(self.llm_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
