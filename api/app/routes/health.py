"""Liveness and readiness probes (section 4.3).

/healthz — liveness: is the process alive? Touches nothing else.
/readyz  — readiness: Chroma reachable + non-empty + embedding pin + Redis.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Request, Response

log = logging.getLogger("rahbar.health")
router = APIRouter()


@router.get("/healthz")
def healthz() -> dict[str, str]:
    """Is the process alive? Must never touch Chroma, Redis or the LLM."""
    return {"status": "alive"}


@router.get("/readyz")
def readyz(request: Request, response: Response) -> dict[str, object]:
    """Return 200 only when every dependency is ready.

    Checks:
    1. Chroma reachable and collection non-empty
    2. Embedding-model pin matches EMBED_MODEL (section 4.4)
    3. Redis reachable (when the cache is configured)
    """
    settings = request.app.state.settings
    retriever = request.app.state.retriever
    checks: dict[str, object] = {}
    all_ok = True

    # ── 1. Chroma ─────────────────────────────────────────────────────────────
    try:
        import chromadb  # type: ignore[import-untyped]
        from chromadb.config import Settings as CS  # type: ignore[import-untyped]

        client = chromadb.HttpClient(
            host=settings.chroma_host,
            port=settings.chroma_port,
            settings=CS(anonymized_telemetry=False),
        )
        col = client.get_collection(settings.collection)
        count = col.count()
        if count == 0:
            checks["chroma"] = {"status": "empty", "count": 0}
            all_ok = False
        else:
            checks["chroma"] = {"status": "ok", "count": count}
    except Exception as exc:
        checks["chroma"] = {"status": "error", "detail": str(exc)}
        all_ok = False

    # ── 2. Embedding-model pin (section 4.4) ──────────────────────────────────
    if hasattr(retriever, "check_embed_pin"):
        pin_ok, detail = retriever.check_embed_pin()
        checks["embed_pin"] = {"status": "ok" if pin_ok else "mismatch", "detail": detail}
        if not pin_ok:
            log.warning("embed_model mismatch detected: %s", detail)
            all_ok = False
    else:
        checks["embed_pin"] = {"status": "skipped"}

    # ── 3. Redis ──────────────────────────────────────────────────────────────
    cache = getattr(request.app.state, "cache", None)
    if cache is not None:
        try:
            cache.ping()
            checks["redis"] = {"status": "ok"}
        except Exception as exc:
            checks["redis"] = {"status": "error", "detail": str(exc)}
            all_ok = False

    if not all_ok:
        response.status_code = 503
        return {"status": "not ready", "checks": checks}

    return {"status": "ready", "checks": checks}
