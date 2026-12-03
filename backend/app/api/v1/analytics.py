import uuid

from fastapi import APIRouter

from app.api.deps import CurrentUserDep, DbSessionDep
from app.schemas.analytics import DashboardSummary, QuizAnalytics
from app.services.analytics import AnalyticsService

router = APIRouter(tags=["analytics"])


@router.get("/dashboard/summary", response_model=DashboardSummary)
async def dashboard_summary(user: CurrentUserDep, session: DbSessionDep) -> DashboardSummary:
    return await AnalyticsService(session).dashboard(user.id)


@router.get("/quizzes/{quiz_id}/analytics", response_model=QuizAnalytics)
async def quiz_analytics(
    quiz_id: uuid.UUID, user: CurrentUserDep, session: DbSessionDep
) -> QuizAnalytics:
    return await AnalyticsService(session).quiz(user.id, quiz_id)
