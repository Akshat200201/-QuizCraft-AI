import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import CurrentUserDep, DbSessionDep
from app.schemas.attempts import (
    AnswerInput,
    AnswerOut,
    AttemptDetail,
    AttemptResult,
    AttemptSummary,
)
from app.schemas.common import Page, PageParams
from app.services.attempts import AttemptService

router = APIRouter(tags=["attempts"])


@router.post("/quizzes/{quiz_id}/attempts", response_model=AttemptDetail, status_code=201)
async def start_attempt(
    quiz_id: uuid.UUID, user: CurrentUserDep, session: DbSessionDep, response: Response
) -> AttemptDetail:
    service = AttemptService(session)
    attempt, created = await service.start(user.id, quiz_id)
    if not created:
        response.status_code = status.HTTP_200_OK
    return await service.detail(attempt)


@router.get("/attempts", response_model=Page[AttemptSummary])
async def list_attempts(
    user: CurrentUserDep,
    session: DbSessionDep,
    page: Annotated[PageParams, Depends()],
    quiz_id: Annotated[uuid.UUID | None, Query()] = None,
    submitted_only: Annotated[bool, Query()] = False,
) -> Page[AttemptSummary]:
    return await AttemptService(session).history(user.id, page, quiz_id, submitted_only)


@router.get("/attempts/{attempt_id}", response_model=AttemptDetail)
async def get_attempt(
    attempt_id: uuid.UUID, user: CurrentUserDep, session: DbSessionDep
) -> AttemptDetail:
    service = AttemptService(session)
    return await service.detail(await service.get_owned(user.id, attempt_id))


@router.put("/attempts/{attempt_id}/answers/{question_id}", response_model=AnswerOut | None)
async def save_answer(
    attempt_id: uuid.UUID,
    question_id: uuid.UUID,
    body: AnswerInput,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> AnswerOut | None:
    service = AttemptService(session)
    attempt = await service.get_owned(user.id, attempt_id, for_update=True)
    return await service.save_answer(attempt, question_id, body)


@router.post("/attempts/{attempt_id}/submit", response_model=AttemptResult)
async def submit_attempt(
    attempt_id: uuid.UUID, user: CurrentUserDep, session: DbSessionDep
) -> AttemptResult:
    service = AttemptService(session)
    attempt = await service.submit(await service.get_owned(user.id, attempt_id, for_update=True))
    return await service.result(attempt)


@router.get("/attempts/{attempt_id}/result", response_model=AttemptResult)
async def get_result(
    attempt_id: uuid.UUID, user: CurrentUserDep, session: DbSessionDep
) -> AttemptResult:
    service = AttemptService(session)
    return await service.result(await service.get_owned(user.id, attempt_id))
