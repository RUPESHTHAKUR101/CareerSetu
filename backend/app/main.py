"""Career Setu API. OpenAPI docs at /docs."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from .api import auth, core
from .core.config import settings
from .core.db import engine
from .core.errors import install as install_errors

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

@asynccontextmanager
async def lifespan(_app: FastAPI):
    from .services.embeddings import warm_up
    warm_up()
    yield


class SecurityHeaders:
    """Plain ASGI middleware, so the counsellor's streaming replies are not buffered."""

    HEADERS = [(b"x-content-type-options", b"nosniff"), (b"x-frame-options", b"DENY"), (b"referrer-policy", b"strict-origin-when-cross-origin")]

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.inner(scope, receive, send)
            return

        async def with_headers(message):
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []), *self.HEADERS]
            await send(message)

        await self.inner(scope, receive, with_headers)


app = FastAPI(title="Career Setu API", version="0.1.0", lifespan=lifespan,
              description="Bilingual (Assamese + English) career and placement navigator.")
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.add_middleware(SecurityHeaders)
install_errors(app)
app.include_router(auth.router, prefix="/api/v1")
app.include_router(core.router, prefix="/api/v1")


def _emb_ready() -> bool:
    from .services.embeddings import is_ready
    return is_ready()


@app.get("/api/v1/health")
def health():
    db_ok = True
    try:
        with engine.connect() as c:
            c.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_ok = False
    from .llm import demo_cache, gateway, providers
    skipped = providers.GeminiProvider.skipped() if settings.llm_provider == "gemini" else {}
    chains = {t: providers.models_for(t) for t in ("fast", "smart")} if settings.llm_enabled else {}
    active = {t: next((m for m in chain if m not in skipped), None) for t, chain in chains.items()}
    return {"ok": db_ok, "db": db_ok, "llm_provider": settings.llm_provider if settings.llm_enabled else "mock",
            "embeddings": settings.embeddings_backend, "embeddings_ready": _emb_ready(),
            "llm": {
                "models": chains, "active_model": active,
                "openrouter": settings.openrouter_enabled,
                "quota": {"skipped_models": skipped, "hints": providers.STATUS["quota_hints"]},
                "last_error": providers.STATUS["last_error"],
                "demo_cache": {"mode": settings.demo_cache_mode,
                               "entries": len(demo_cache.entries()) if settings.demo_cache_mode != "off" else None},
                "last_call": {"task": gateway.LAST["task"], "source": gateway.LAST["source"],
                              "model": providers.STATUS["last_model"]},
            }}
