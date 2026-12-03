"""Shared FastAPI dependencies: settings, DB session, auth, CSRF, rate limiting."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.api.cookies import ACCESS_COOKIE, CSRF_COOKIE, CSRF_HEADER
from app.core.config import Settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.rate_limit import RateLimiter
from app.core.security import decode_access_token, tokens_equal
from app.db.session import session_scope
from app.models.user import User
from app.services.context import ServiceContext

_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# Endpoints that establish a session; there is no ambient credential to abuse yet.
_CSRF_EXEMPT_SUFFIXES = ("/auth/login", "/auth/register")


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_engine(request: Request) -> AsyncEngine:
    engine: AsyncEngine = request.app.state.engine
    return engine


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    async for session in session_scope(request.app.state.session_factory):
        yield session


def get_rate_limiter(request: Request) -> RateLimiter:
    limiter: RateLimiter = request.app.state.rate_limiter
    return limiter


def client_ip(request: Request) -> str:
    # uvicorn's --proxy-headers rewrites request.client from X-Forwarded-For when the
    # immediate peer is a trusted proxy (FORWARDED_ALLOW_IPS).
    return request.client.host if request.client else "unknown"


def get_service_context(request: Request) -> ServiceContext:
    ctx: ServiceContext = request.app.state.ctx
    return ctx


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
ServiceContextDep = Annotated[ServiceContext, Depends(get_service_context)]
EngineDep = Annotated[AsyncEngine, Depends(get_engine)]
# scope="function": the session commits *before* the response is sent. With the default
# request scope FastAPI runs yield-dependency teardown after responding, so a client could
# see "200 published" and then read the old row (or the commit could fail after a 200).
DbSessionDep = Annotated[AsyncSession, Depends(get_db_session, scope="function")]
RateLimiterDep = Annotated[RateLimiter, Depends(get_rate_limiter)]


async def csrf_protect(request: Request) -> None:
    """Double-submit CSRF check for every state-changing API request."""
    if request.method in _SAFE_METHODS or request.url.path.endswith(_CSRF_EXEMPT_SUFFIXES):
        return
    cookie = request.cookies.get(CSRF_COOKIE)
    header = request.headers.get(CSRF_HEADER)
    if not cookie or not header or not tokens_equal(cookie, header):
        raise ForbiddenError(
            "Your session could not be verified. Please refresh the page and try again.",
            code="csrf_failed",
        )


async def get_current_user(request: Request, session: DbSessionDep, settings: SettingsDep) -> User:
    token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise UnauthorizedError()
    user_id = decode_access_token(token, settings.jwt_secret_key.get_secret_value())
    if user_id is None:
        raise UnauthorizedError("Your session has expired.", code="token_expired")
    user = await session.get(User, user_id)
    if user is None or user.status != "active":
        raise UnauthorizedError()
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]
