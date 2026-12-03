from fastapi import APIRouter, Request, Response, status

from app.api.cookies import REFRESH_COOKIE, clear_auth_cookies, set_auth_cookies
from app.api.deps import (
    CurrentUserDep,
    DbSessionDep,
    RateLimiterDep,
    SettingsDep,
    client_ip,
)
from app.core.errors import UnauthorizedError
from app.schemas.auth import LoginRequest, RegisterRequest, UserOut
from app.services.auth import AuthService, normalize_email

router = APIRouter(prefix="/auth", tags=["auth"])
users_router = APIRouter(prefix="/users", tags=["users"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    session: DbSessionDep,
    settings: SettingsDep,
    limiter: RateLimiterDep,
) -> UserOut:
    limiter.hit(f"register:{client_ip(request)}", settings.register_rate_limit_per_hour, 3600)
    service = AuthService(session, settings)
    user = await service.register(body.email, body.password, body.display_name)
    tokens = await service.issue_tokens(user)
    set_auth_cookies(response, settings, tokens.access_token, tokens.refresh_token)
    return UserOut.model_validate(user)


@router.post("/login", response_model=UserOut)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    session: DbSessionDep,
    settings: SettingsDep,
    limiter: RateLimiterDep,
) -> UserOut:
    limit = settings.login_rate_limit_per_minute
    limiter.hit(f"login:{client_ip(request)}:{normalize_email(body.email)}", limit, 60)
    limiter.hit(f"login-ip:{client_ip(request)}", limit * 5, 60)
    service = AuthService(session, settings)
    user = await service.authenticate(body.email, body.password)
    tokens = await service.issue_tokens(user)
    set_auth_cookies(response, settings, tokens.access_token, tokens.refresh_token)
    return UserOut.model_validate(user)


@router.post("/refresh", response_model=UserOut)
async def refresh(
    request: Request, response: Response, session: DbSessionDep, settings: SettingsDep
) -> UserOut:
    token = request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise UnauthorizedError("Your session has expired. Please sign in again.")
    user, tokens = await AuthService(session, settings).refresh(token)
    set_auth_cookies(response, settings, tokens.access_token, tokens.refresh_token)
    return UserOut.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request, response: Response, session: DbSessionDep, settings: SettingsDep
) -> Response:
    await AuthService(session, settings).logout(request.cookies.get(REFRESH_COOKIE))
    response.status_code = status.HTTP_204_NO_CONTENT
    clear_auth_cookies(response, settings)
    return response


@users_router.get("/me", response_model=UserOut)
async def me(user: CurrentUserDep) -> UserOut:
    return UserOut.model_validate(user)
