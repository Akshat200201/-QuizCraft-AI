"""Liveness and readiness probes (BRD §19)."""

import asyncio
import logging
from typing import Literal

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.api.deps import EngineDep
from app.db.session import ping_database

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])

READINESS_TIMEOUT_SECONDS = 3.0


class LiveResponse(BaseModel):
    status: Literal["ok"]


class ReadyResponse(BaseModel):
    status: Literal["ok", "unavailable"]
    checks: dict[str, Literal["ok", "unavailable"]]


@router.get("/live", response_model=LiveResponse)
async def live() -> LiveResponse:
    """Process is up. Does not touch dependencies."""
    return LiveResponse(status="ok")


@router.get(
    "/ready",
    response_model=ReadyResponse,
    responses={503: {"model": ReadyResponse}},
)
async def ready(engine: EngineDep) -> ReadyResponse | JSONResponse:
    """Dependencies (database) are reachable; safe to receive traffic."""
    try:
        await asyncio.wait_for(ping_database(engine), timeout=READINESS_TIMEOUT_SECONDS)
    except Exception as exc:
        # Log the type only; connection errors can include the DSN host/user.
        logger.warning("readiness_db_unavailable", extra={"error_type": type(exc).__name__})
        body = ReadyResponse(status="unavailable", checks={"database": "unavailable"})
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=body.model_dump()
        )
    return ReadyResponse(status="ok", checks={"database": "ok"})
