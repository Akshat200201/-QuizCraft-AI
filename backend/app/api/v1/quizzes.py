import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import (
    CurrentUserDep,
    DbSessionDep,
    RateLimiterDep,
    ServiceContextDep,
)
from app.schemas.common import Page, PageParams
from app.schemas.questions import QuestionInput, QuestionOut
from app.schemas.quizzes import QuizCreate, QuizDetail, QuizListFilters, QuizSummary, QuizUpdate
from app.services.questions import QuestionService
from app.services.quizzes import QuizService, question_to_out

router = APIRouter(prefix="/quizzes", tags=["quizzes"])


@router.get("", response_model=Page[QuizSummary])
async def list_quizzes(
    user: CurrentUserDep,
    session: DbSessionDep,
    filters: Annotated[QuizListFilters, Query()],
    page: Annotated[PageParams, Depends()],
) -> Page[QuizSummary]:
    return await QuizService(session).list_quizzes(user.id, filters, page)


@router.post("", response_model=QuizDetail, status_code=status.HTTP_201_CREATED)
async def create_quiz(body: QuizCreate, user: CurrentUserDep, session: DbSessionDep) -> QuizDetail:
    service = QuizService(session)
    quiz = await service.create_manual(user.id, body)
    return await service.detail(await service.get_owned(user.id, quiz.id))


@router.get("/{quiz_id}", response_model=QuizDetail)
async def get_quiz(quiz_id: uuid.UUID, user: CurrentUserDep, session: DbSessionDep) -> QuizDetail:
    service = QuizService(session)
    return await service.detail(await service.get_owned(user.id, quiz_id))


@router.patch("/{quiz_id}", response_model=QuizDetail)
async def update_quiz(
    quiz_id: uuid.UUID, body: QuizUpdate, user: CurrentUserDep, session: DbSessionDep
) -> QuizDetail:
    service = QuizService(session)
    quiz = await service.update(await service.get_owned(user.id, quiz_id, for_update=True), body)
    return await service.detail(quiz)


@router.delete("/{quiz_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_quiz(quiz_id: uuid.UUID, user: CurrentUserDep, session: DbSessionDep) -> Response:
    service = QuizService(session)
    await service.delete(await service.get_owned(user.id, quiz_id, for_update=True))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{quiz_id}/publish", response_model=QuizDetail)
async def publish_quiz(
    quiz_id: uuid.UUID, user: CurrentUserDep, session: DbSessionDep
) -> QuizDetail:
    service = QuizService(session)
    quiz = await service.publish(await service.get_owned(user.id, quiz_id, for_update=True))
    return await service.detail(quiz)


@router.post("/{quiz_id}/unpublish", response_model=QuizDetail)
async def unpublish_quiz(
    quiz_id: uuid.UUID, user: CurrentUserDep, session: DbSessionDep
) -> QuizDetail:
    service = QuizService(session)
    quiz = await service.unpublish(await service.get_owned(user.id, quiz_id, for_update=True))
    return await service.detail(quiz)


@router.post("/{quiz_id}/duplicate", response_model=QuizDetail, status_code=201)
async def duplicate_quiz(
    quiz_id: uuid.UUID, user: CurrentUserDep, session: DbSessionDep
) -> QuizDetail:
    service = QuizService(session)
    copy = await service.duplicate(await service.get_owned(user.id, quiz_id))
    return await service.detail(await service.get_owned(user.id, copy.id))


# --------------------------------------------------------------------------- questions


@router.post("/{quiz_id}/questions", response_model=QuestionOut, status_code=201)
async def add_question(
    quiz_id: uuid.UUID, body: QuestionInput, user: CurrentUserDep, session: DbSessionDep
) -> QuestionOut:
    quiz = await QuizService(session).get_owned(user.id, quiz_id, for_update=True)
    question = await QuestionService(session).add(quiz, body)
    await session.refresh(question)
    return question_to_out(question)


@router.patch("/{quiz_id}/questions/{question_id}", response_model=QuestionOut)
async def update_question(
    quiz_id: uuid.UUID,
    question_id: uuid.UUID,
    body: QuestionInput,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> QuestionOut:
    quiz = await QuizService(session).get_owned(user.id, quiz_id, for_update=True)
    question = await QuestionService(session).update(quiz, question_id, body)
    await session.refresh(question)
    return question_to_out(question)


@router.delete("/{quiz_id}/questions/{question_id}", status_code=204)
async def delete_question(
    quiz_id: uuid.UUID, question_id: uuid.UUID, user: CurrentUserDep, session: DbSessionDep
) -> Response:
    quiz = await QuizService(session).get_owned(user.id, quiz_id, for_update=True)
    await QuestionService(session).delete(quiz, question_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{quiz_id}/questions/{question_id}/regenerate", response_model=QuestionOut)
async def regenerate_question(
    quiz_id: uuid.UUID,
    question_id: uuid.UUID,
    user: CurrentUserDep,
    session: DbSessionDep,
    ctx: ServiceContextDep,
    limiter: RateLimiterDep,
) -> QuestionOut:
    limiter.hit(f"generation:{user.id}", ctx.settings.generation_rate_limit_per_hour, 3600)
    quiz = await QuizService(session).get_owned(user.id, quiz_id, for_update=True)
    question = await QuestionService(session).regenerate(quiz, question_id, ctx)
    await session.refresh(question)
    return question_to_out(question)
