"""Prometheus metrics at /metrics (section 4.8).

Expose request and stage latency, cache hit counts, abstentions, fallbacks, and
provider-reported input/output token counts.
"""

from __future__ import annotations

from fastapi import APIRouter, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

router = APIRouter()

@router.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
