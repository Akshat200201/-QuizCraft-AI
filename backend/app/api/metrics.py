"""Prometheus-format metrics endpoint (outside /api/v1; not proxied by the frontend)."""

import secrets

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse

from app.api.deps import SettingsDep
from app.core.errors import NotFoundError, UnauthorizedError
from app.core.metrics import metrics

router = APIRouter(tags=["metrics"])


@router.get("/metrics", response_class=PlainTextResponse, include_in_schema=False)
async def metrics_endpoint(request: Request, settings: SettingsDep) -> PlainTextResponse:
    if not settings.metrics_enabled:
        raise NotFoundError("Not found.")
    if settings.metrics_token:
        supplied = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
        if not secrets.compare_digest(supplied, settings.metrics_token):
            raise UnauthorizedError("Metrics token required.")
    return PlainTextResponse(metrics.render(), media_type="text/plain; version=0.0.4")
