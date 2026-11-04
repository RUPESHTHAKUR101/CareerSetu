"""Career Setu API. OpenAPI docs at /docs."""
from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from .api import auth, core
from .core.config import settings
from .core.db import engine
from .core.errors import error_body, install as install_errors

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

@asynccontextmanager
async def lifespan(_app: FastAPI):
    from .services.embeddings import warm_up
    warm_up()
    from .services.role_market import start_scheduler
    start_scheduler()
    yield


class SecurityHeaders:
    """Plain ASGI middleware, so the counsellor's streaming replies are not buffered."""

    HEADERS = [(b"x-content-type-options", b"nosniff"), (b"x-frame-options", b"DENY"), (b"referrer-policy", b"strict-origin-when-cross-origin")]
    # The API returns data, never pages. /docs is a page that loads its own scripts, so it is left out.
    CSP = (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'")

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.inner(scope, receive, send)
            return

        async def with_headers(message):
            if message["type"] == "http.response.start":
                extra = [] if scope["path"].startswith(("/docs", "/redoc", "/openapi")) else [self.CSP]
                message["headers"] = [*message.get("headers", []), *self.HEADERS, *extra]
            await send(message)

        await self.inner(scope, receive, with_headers)


class BodyLimit:
    """Refuses oversized requests before they are read into memory. Plain ASGI middleware, like SecurityHeaders."""

    JSON_BYTES = 1024 * 1024

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.inner(scope, receive, send)
            return
        limit = settings.max_upload_mb * 1024 * 1024 + 64 * 1024 if scope["path"].endswith("/resumes") else self.JSON_BYTES
        headers = dict(scope.get("headers") or [])
        declared = headers.get(b"content-length", b"")
        if declared.isdigit() and int(declared) > limit:
            await self._refuse(send)
            return
        seen = 0

        class TooBig(Exception):
            pass

        async def counted():
            nonlocal seen
            message = await receive()
            seen += len(message.get("body", b""))
            if seen > limit:      # no declared size (chunked): stop once the limit is passed
                raise TooBig
            return message

        try:
            await self.inner(scope, counted, send)
        except TooBig:
            await self._refuse(send)

    @staticmethod
    async def _refuse(send) -> None:
        body = json.dumps(error_body("file_too_large")).encode()
        await send({"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": body})


app = FastAPI(title="Career Setu API", version="0.1.0", lifespan=lifespan,
              docs_url="/docs" if settings.docs_enabled else None, redoc_url="/redoc" if settings.docs_enabled else None,
              openapi_url="/openapi.json" if settings.docs_enabled else None,
              description="Bilingual (Assamese + English) career and placement navigator.")
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.add_middleware(BodyLimit)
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
    from .llm import budget, demo_cache, gateway, providers
    skipped = providers.GeminiProvider.skipped() if settings.llm_provider == "gemini" else {}
    two_keys = settings.llm_provider == "gemini" and bool(settings.llm_api_key_guidance)
    chains = {t: providers.models_for(t) for t in ("fast", "smart")} if settings.llm_enabled else {}
    active = {t: next((m for m in chain if m not in skipped), None) for t, chain in chains.items()}
    return {"ok": db_ok, "db": db_ok, "llm_provider": settings.llm_provider if settings.llm_enabled else "mock",
            "embeddings": settings.embeddings_backend, "embeddings_ready": _emb_ready(),
            "llm": {
                "models": chains, "active_model": active, "separate_parsing_key": two_keys,
                "openrouter": settings.openrouter_enabled,
                "budget": budget.status() if settings.llm_provider == "anthropic" else None,
                "quota": {"skipped_models": skipped, "hints": providers.STATUS["quota_hints"]},
                "last_error": providers.STATUS["last_error"],
                "demo_cache": {"mode": settings.demo_cache_mode,
                               "entries": len(demo_cache.entries()) if settings.demo_cache_mode != "off" else None},
                "last_call": {"task": gateway.LAST["task"], "source": gateway.LAST["source"],
                              "model": providers.STATUS["last_model"]},
            }}
