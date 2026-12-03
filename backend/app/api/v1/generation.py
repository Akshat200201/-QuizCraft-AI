import uuid
from typing import Annotated

from fastapi import APIRouter, Header, Response, status

from app.api.deps import (
    CurrentUserDep,
    DbSessionDep,
    RateLimiterDep,
    ServiceContextDep,
)
from app.schemas.generation import (
    GenerationJobOut,
    GenerationRequest,
    ModeDetectRequest,
    ModeDetectResponse,
)
from app.services.generation import GenerationService, job_to_out

router = APIRouter(prefix="/quiz-generations", tags=["generation"])

IdempotencyKey = Annotated[
    str | None, Header(alias="Idempotency-Key", max_length=80, pattern=r"^[A-Za-z0-9_.:-]+$")
]


@router.post("/detect-mode", response_model=ModeDetectResponse)
async def detect_mode(
    body: ModeDetectRequest, user: CurrentUserDep, session: DbSessionDep, ctx: ServiceContextDep
) -> ModeDetectResponse:
    """Suggest technical/non-technical mode so the user can confirm it before generating."""
    return await GenerationService(session, ctx).detect_mode(user, body)


@router.post(
    "",
    response_model=GenerationJobOut,
    status_code=status.HTTP_202_ACCEPTED,
    responses={200: {"model": GenerationJobOut, "description": "Existing job (same key)"}},
)
async def create_generation(
    body: GenerationRequest,
    response: Response,
    user: CurrentUserDep,
    session: DbSessionDep,
    ctx: ServiceContextDep,
    limiter: RateLimiterDep,
    idempotency_key: IdempotencyKey = None,
) -> GenerationJobOut:
    service = GenerationService(session, ctx)
    if not (idempotency_key and await service.find_by_key(user.id, idempotency_key)):
        limiter.hit(f"generation:{user.id}", ctx.settings.generation_rate_limit_per_hour, 3600)
    job, created = await service.create(user, body, idempotency_key)
    if not created:
        response.status_code = status.HTTP_200_OK
    return job_to_out(job)


@router.get("/{job_id}", response_model=GenerationJobOut)
async def get_generation(
    job_id: uuid.UUID, user: CurrentUserDep, session: DbSessionDep, ctx: ServiceContextDep
) -> GenerationJobOut:
    return job_to_out(await GenerationService(session, ctx).get(user, job_id))


@router.post("/{job_id}/retry", response_model=GenerationJobOut, status_code=202)
async def retry_generation(
    job_id: uuid.UUID,
    user: CurrentUserDep,
    session: DbSessionDep,
    ctx: ServiceContextDep,
    limiter: RateLimiterDep,
) -> GenerationJobOut:
    limiter.hit(f"generation:{user.id}", ctx.settings.generation_rate_limit_per_hour, 3600)
    return job_to_out(await GenerationService(session, ctx).retry(user, job_id))
