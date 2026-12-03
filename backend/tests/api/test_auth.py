import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from app.models.user import RefreshToken, User
from tests.conftest import DEFAULT_PASSWORD, AppFactory, new_client, register

pytestmark = pytest.mark.db


async def test_register_sets_cookies_and_returns_user(db_client: AsyncClient) -> None:
    response = await db_client.post(
        "/api/v1/auth/register",
        json={"email": "  Alice@Example.com ", "password": DEFAULT_PASSWORD, "display_name": "Al"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "alice@example.com"
    assert body["display_name"] == "Al"
    assert "password" not in response.text and "hash" not in response.text
    set_cookie = " ".join(response.headers.get_list("set-cookie"))
    assert "qc_access=" in set_cookie and "HttpOnly" in set_cookie
    assert "qc_refresh=" in set_cookie and "Path=/api/v1/auth" in set_cookie

    me = await db_client.get("/api/v1/users/me")
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"


async def test_password_is_hashed_with_argon2(db_app: FastAPI, db_client: AsyncClient) -> None:
    await register(db_client)
    async with db_app.state.session_factory() as session:
        user = (await session.execute(select(User))).scalar_one()
    assert user.password_hash.startswith("$argon2id$")
    assert DEFAULT_PASSWORD not in user.password_hash


async def test_duplicate_email_rejected(db_client: AsyncClient) -> None:
    await register(db_client)
    response = await db_client.post(
        "/api/v1/auth/register", json={"email": "ALICE@example.com", "password": DEFAULT_PASSWORD}
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"


@pytest.mark.parametrize("password", ["short1", "allletterspassword", "12345678901"])
async def test_weak_passwords_rejected(db_client: AsyncClient, password: str) -> None:
    response = await db_client.post(
        "/api/v1/auth/register", json={"email": "a@example.com", "password": password}
    )
    assert response.status_code == 422
    assert password not in response.text


async def test_login_success_and_wrong_password(db_app: FastAPI) -> None:
    async with new_client(db_app) as c:
        await register(c)
    async with new_client(db_app) as c:
        bad = await c.post(
            "/api/v1/auth/login", json={"email": "alice@example.com", "password": "nope-123"}
        )
        assert bad.status_code == 401
        assert bad.json()["error"]["code"] == "invalid_credentials"

        unknown = await c.post(
            "/api/v1/auth/login", json={"email": "ghost@example.com", "password": "nope-123"}
        )
        assert unknown.json()["error"]["message"] == bad.json()["error"]["message"]

        ok = await c.post(
            "/api/v1/auth/login", json={"email": "alice@example.com", "password": DEFAULT_PASSWORD}
        )
        assert ok.status_code == 200
        assert (await c.get("/api/v1/users/me")).status_code == 200


async def test_me_requires_authentication(db_client: AsyncClient) -> None:
    response = await db_client.get("/api/v1/users/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


async def test_tampered_access_token_rejected(db_client: AsyncClient) -> None:
    await register(db_client)
    db_client.cookies.set("qc_access", "eyJhbGciOiJub25lIn0.eyJzdWIiOiJ4In0.")
    assert (await db_client.get("/api/v1/users/me")).status_code == 401


async def test_mutations_require_csrf_token(user_client: AsyncClient) -> None:
    response = await user_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": "wrong"})
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_failed"


async def test_logout_revokes_refresh_and_clears_cookies(
    db_app: FastAPI, user_client: AsyncClient
) -> None:
    old_refresh = user_client.cookies.get("qc_refresh")
    response = await user_client.post("/api/v1/auth/logout")
    assert response.status_code == 204
    assert (await user_client.get("/api/v1/users/me")).status_code == 401

    async with new_client(db_app) as attacker:
        attacker.cookies.set("qc_refresh", old_refresh or "", path="/api/v1/auth")
        attacker.cookies.set("qc_csrf", "x")
        reused = await attacker.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": "x"})
        assert reused.status_code == 401


async def test_refresh_rotates_token(db_app: FastAPI, user_client: AsyncClient) -> None:
    first = user_client.cookies.get("qc_refresh")
    response = await user_client.post("/api/v1/auth/refresh")
    assert response.status_code == 200
    second = user_client.cookies.get("qc_refresh")
    assert first and second and first != second
    async with db_app.state.session_factory() as session:
        tokens = (await session.execute(select(RefreshToken))).scalars().all()
    assert len(tokens) == 2
    assert sum(t.revoked_at is None for t in tokens) == 1


async def test_login_rate_limited(app_factory: AppFactory) -> None:
    app = await app_factory(rate_limit_enabled=True, login_rate_limit_per_minute=3)
    async with new_client(app) as c:
        codes = [
            (
                await c.post(
                    "/api/v1/auth/login", json={"email": "x@example.com", "password": "bad-pass1"}
                )
            ).status_code
            for _ in range(4)
        ]
    assert codes == [401, 401, 401, 429]
