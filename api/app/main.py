"""The API process. It reads the index; it never builds it (section 4.2).

Run locally with stubs:   make dev     (then open http://localhost:8000)
Run in the container:     uvicorn app.main:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .logjson import configure_logging, request_id_var
from .observability import LATENCY, REQUESTS
from .providers.llm import get_provider
from .retrieval import get_retriever
from .routes import ask, health, metrics

log = logging.getLogger("rahbar.api")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    app.state.settings = settings
    app.state.retriever = get_retriever(settings)
    app.state.provider = get_provider(settings)

    # Wire up the semantic cache when Redis is configured
    app.state.cache = None
    redis_url = os.environ.get("REDIS_URL", "")
    if redis_url:
        try:
            from .services.cache import SemanticCache
            app.state.cache = SemanticCache(
                redis_url=redis_url,
                embed_model=settings.embed_model,
                ollama_url=settings.ollama_url,
                similarity_threshold=settings.cache_similarity_threshold,
            )
            log.info("semantic cache enabled", extra={"redis_url": redis_url})
        except Exception as exc:
            log.warning("semantic cache init failed (continuing without cache): %s", exc)

    # Embedding-pin check at startup — log a warning if mismatched.
    # /readyz will also report the mismatch and refuse traffic (section 4.4).
    retriever = app.state.retriever
    if hasattr(retriever, "check_embed_pin"):
        pin_ok, detail = retriever.check_embed_pin()
        if not pin_ok:
            log.warning(
                "embed_model mismatch at startup — /readyz will return 503",
                extra={"detail": detail},
            )

    log.info(
        "api started",
        extra={
            "retriever": settings.retriever,
            "llm_provider": settings.llm_provider,
            "embed_model": settings.embed_model,
            "top_k": settings.top_k,
        },
    )
    yield


app = FastAPI(title="RAHBAR API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:9001", "http://localhost:9001"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Request-ID"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):  # type: ignore[no-untyped-def]
    rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    token = request_id_var.set(rid)
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = rid
        return response
    finally:
        route = request.scope.get("route")
        path = getattr(route, "path", "unmatched")
        elapsed = time.perf_counter() - start
        REQUESTS.labels(path=path, status=str(status)).inc()
        LATENCY.labels(path=path).observe(elapsed)
        if path not in ("/healthz", "/readyz", "/metrics"):
            log.info("request", extra={"path": path, "status": status,
                                       "ms": round(elapsed * 1000, 1)})
        request_id_var.reset(token)


app.include_router(health.router)
app.include_router(metrics.router)
app.include_router(ask.router)

_ui_dir = os.environ.get("SERVE_UI_DIR")
if _ui_dir:
    app.mount("/", StaticFiles(directory=_ui_dir, html=True), name="ui")
