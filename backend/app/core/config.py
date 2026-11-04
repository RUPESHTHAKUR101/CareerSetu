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

    llm_provider: str = "mock"          # openrouter | gemini | anthropic | mock
    llm_api_key: str = ""
    # Optional second Gemini key: LLM_API_KEY then reads resumes and this one does everything else (recommendations,
    # the counsellor, roadmaps ...), so neither job can use up the other's quota. Empty: LLM_API_KEY does everything.
    llm_api_key_guidance: str = ""
    # Each accepts an ordered, comma-separated list: on 429/503/quota the next model is tried (quota is per model).
    llm_model_fast: str = ""
    llm_model_smart: str = ""
    llm_timeout_seconds: int = 60
    # Spending cap for Claude, in US dollars. Can be lowered here, never raised past budget.HARD_CEILING_USD.
    llm_budget_usd: float = 9.50
    # OpenRouter (OpenAI-compatible, free models). Primary provider when LLM_PROVIDER=openrouter; otherwise an optional
    # last-resort fallback used only when the key is set. OPENROUTER_MODELS is an ordered, comma-separated chain.
    openrouter_api_key: str = ""
    openrouter_models: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    # Record real AI answers and replay them later with zero API calls: record | replay | off
    llm_demo_cache: str = "off"

    embeddings_backend: str = "e5"      # e5 | hash
    embeddings_model: str = "intfloat/multilingual-e5-base"
    hf_home: str = ""                   # optional model cache folder (e.g. on a drive with free space)

    xlit_url: str = ""
    adzuna_app_id: str = ""             # optional market-data API (scripts.market_refresh --api, "Refresh now")
    adzuna_app_key: str = ""
    # FreeHire (freehire.me) live job source. Off by default: without an API plan its API is for personal and
    # non-commercial use only; showing its postings to students needs a plan (D-46). The key is that plan's token.
    freehire_enabled: bool = True
    freehire_api_key: str = ""
    freehire_base_url: str = "https://freehire.me/api/v1"
    freehire_countries: str = "in"
    freehire_cities: str = "Guwahati,Dibrugarh,Jorhat,Silchar,Tezpur,Shillong"   # North-East first, for Assam students
    freehire_per_role: int = 50
    freehire_user_agent: str = "career-setu/1.0 (+https://github.com/RUPESHTHAKUR101/CareerSetu)"

    cors_origins: str = "http://localhost:5173"
    # "Continue with Google": the Firebase project whose sign-in tokens are accepted. Public, not a secret. Empty turns it off.
    firebase_project_id: str = ""

    # Email (verification codes, password reset). With no SMTP_HOST the code is written to the server log and to
    # var/outbox/ (development only); EMAIL_DEV_ECHO=true also returns it in the API response (tests, local demos).
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "Career Setu <no-reply@careersetu.local>"
    smtp_starttls: bool = True
    email_dev_echo: bool = False
    require_email_verification: bool = True
    # "Start demo" on the landing page: a throwaway, pre-verified student on a reserved domain (no inbox exists there),
    # created by the server and limited like registration. Set false to switch demos off.
    demo_accounts_enabled: bool = True
    email_code_minutes: int = 15
    role_market_refresh_minutes: int = 45   # live demand on the role screen; 0 turns it off
    jobs_refresh_hours: int = 6       # how long fetched FreeHire postings count as fresh for a student's searches
    ai_rate_limit_per_minute: int = 20
    login_failures_allowed: int = 10   # wrong passwords per email in 5 minutes; 0 turns the limit off
    register_rate_limit_per_minute: int = 60   # new accounts per address, high enough for a class on one network; 0 turns the limit off
    forgot_rate_limit_per_minute: int = 10   # password-reset emails per address; 0 turns the limit off
    demo_account_days: int = 7        # "Start demo" accounts are removed after this long
    docs_enabled: bool = True         # /docs and /openapi.json; set false on a public server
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
        if self.llm_provider == "openrouter":
            return bool(self.openrouter_key)
        return self.llm_provider in ("gemini", "anthropic") and bool(self.llm_api_key)

    @property
    def openrouter_key(self) -> str:
        """OPENROUTER_API_KEY, or LLM_API_KEY when OpenRouter is the primary provider."""
        return self.openrouter_api_key or (self.llm_api_key if self.llm_provider == "openrouter" else "")

    @property
    def openrouter_enabled(self) -> bool:
        """OpenRouter as the secondary (fallback) provider behind Gemini. Never behind Claude, which runs Sonnet only."""
        return bool(self.openrouter_api_key) and self.llm_provider not in ("mock", "openrouter", "anthropic")

    @property
    def demo_cache_mode(self) -> str:
        m = (self.llm_demo_cache or "off").strip().lower()
        return m if m in ("record", "replay") else "off"

    @property
    def demo_cache_dir(self) -> Path:
        return self.var_dir / "demo_cache"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
if settings.hf_home:
    import os as _os
    _os.environ.setdefault("HF_HOME", settings.hf_home)
