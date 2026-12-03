"""Aggregates all v1 feature routers."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import SettingsDep, csrf_protect
from app.api.v1 import analytics, attempts, auth, documents, generation, quizzes

api_router = APIRouter(dependencies=[Depends(csrf_protect)])


class MetaResponse(BaseModel):
    name: str
    version: str
    environment: str


@api_router.get("/meta", response_model=MetaResponse, tags=["meta"])
async def meta(settings: SettingsDep) -> MetaResponse:
    """Non-sensitive service metadata; used by the frontend to verify connectivity."""
    return MetaResponse(name=settings.app_name, version="0.1.0", environment=settings.app_env)


api_router.include_router(auth.router)
api_router.include_router(auth.users_router)
api_router.include_router(documents.router)
api_router.include_router(generation.router)
api_router.include_router(quizzes.router)
api_router.include_router(attempts.router)
api_router.include_router(analytics.router)
