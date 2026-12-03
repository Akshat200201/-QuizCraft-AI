"""Auth cookie handling.

- ``qc_access``  httpOnly JWT access token, sent on every API request.
- ``qc_refresh`` httpOnly opaque refresh token, scoped to the auth endpoints only.
- ``qc_csrf``    readable CSRF token; the client echoes it in ``X-CSRF-Token``
                 (double-submit) for every state-changing request.
- ``qc_session`` non-sensitive "signed in" hint so the frontend can redirect early.
"""

import secrets

from fastapi import Response

from app.core.config import Settings

ACCESS_COOKIE = "qc_access"
REFRESH_COOKIE = "qc_refresh"
CSRF_COOKIE = "qc_csrf"
SESSION_HINT_COOKIE = "qc_session"
CSRF_HEADER = "X-CSRF-Token"


def set_auth_cookies(
    response: Response, settings: Settings, access_token: str, refresh_token: str
) -> None:
    secure = settings.secure_cookies
    refresh_max_age = settings.refresh_token_expire_days * 24 * 3600
    response.set_cookie(
        ACCESS_COOKIE,
        access_token,
        max_age=settings.access_token_expire_minutes * 60,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=refresh_max_age,
        httponly=True,
        secure=secure,
        samesite="strict",
        path=f"{settings.api_v1_prefix}/auth",
    )
    response.set_cookie(
        CSRF_COOKIE,
        secrets.token_urlsafe(32),
        max_age=refresh_max_age,
        httponly=False,
        secure=secure,
        samesite="strict",
        path="/",
    )
    response.set_cookie(
        SESSION_HINT_COOKIE,
        "1",
        max_age=refresh_max_age,
        httponly=False,
        secure=secure,
        samesite="lax",
        path="/",
    )


def clear_auth_cookies(response: Response, settings: Settings) -> None:
    secure = settings.secure_cookies
    response.delete_cookie(ACCESS_COOKIE, path="/", secure=secure, httponly=True, samesite="lax")
    response.delete_cookie(
        REFRESH_COOKIE,
        path=f"{settings.api_v1_prefix}/auth",
        secure=secure,
        httponly=True,
        samesite="strict",
    )
    response.delete_cookie(CSRF_COOKIE, path="/", secure=secure, samesite="strict")
    response.delete_cookie(SESSION_HINT_COOKIE, path="/", secure=secure, samesite="lax")
