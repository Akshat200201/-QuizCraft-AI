import asyncio
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import Settings
from app.main import create_app

# Points nowhere by default so unit tests never touch a real database.
UNREACHABLE_DB = "postgresql+asyncpg://nobody:nothing@127.0.0.1:1/none"
BACKEND_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PASSWORD = "correct-horse-9"
# Uploaded test files go to a throwaway, git-ignored folder.
TEST_STORAGE = BACKEND_ROOT / "storage" / "_test"


def make_settings(database_url: str, **overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "app_env": "test",
        "database_url": database_url,
        "log_json": False,
        "db_connect_timeout_seconds": 2.0,
        "allowed_origins": ["http://localhost:3000"],
        "jwt_secret_key": "test-secret-key-that-is-long-enough-123456",
        "rate_limit_enabled": False,
        "ai_provider": "stub",
        "gemini_retry_base_delay_seconds": 0,
        "local_storage_path": str(TEST_STORAGE),
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


async def _add_csrf_header(request: Request) -> None:
    """Mimic the frontend: echo the qc_csrf cookie in X-CSRF-Token."""
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    for part in request.headers.get("cookie", "").split(";"):
        name, _, value = part.strip().partition("=")
        if name == "qc_csrf" and "X-CSRF-Token" not in request.headers:
            request.headers["X-CSRF-Token"] = value


def new_client(app: FastAPI, *, raise_app_exceptions: bool = True) -> AsyncClient:
    return AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=raise_app_exceptions),
        base_url="http://testserver",
        event_hooks={"request": [_add_csrf_header]},
    )


@pytest.fixture
def test_database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set; skipping database-backed test")
    return url


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """App client with an unreachable database (for tests that must not need one)."""
    app = create_app(make_settings(UNREACHABLE_DB, db_connect_timeout_seconds=1.0))
    async with app.router.lifespan_context(app), new_client(app) as c:
        yield c


_migrated: set[str] = set()


async def _prepare_database(url: str) -> None:
    if url not in _migrated:
        cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
        cfg.set_main_option("sqlalchemy.url", url)
        await asyncio.to_thread(command.upgrade, cfg, "head")
        _migrated.add(url)
    engine = create_async_engine(url)
    try:
        async with engine.begin() as conn:
            tables = (
                (
                    await conn.execute(
                        text(
                            "SELECT tablename FROM pg_tables WHERE schemaname = 'public' "
                            "AND tablename <> 'alembic_version'"
                        )
                    )
                )
                .scalars()
                .all()
            )
            if tables:
                joined = ", ".join(f'"{t}"' for t in tables)
                await conn.execute(text(f"TRUNCATE {joined} RESTART IDENTITY CASCADE"))
    finally:
        await engine.dispose()


AppFactory = Callable[..., Awaitable[FastAPI]]


@pytest.fixture
async def app_factory(test_database_url: str) -> AsyncIterator[AppFactory]:
    """Create a migrated, empty-database app; settings can be overridden per test."""
    await _prepare_database(test_database_url)
    stack: list[FastAPI] = []
    contexts: list[Any] = []

    async def factory(**overrides: Any) -> FastAPI:
        app = create_app(make_settings(test_database_url, **overrides))
        ctx = app.router.lifespan_context(app)
        await ctx.__aenter__()
        stack.append(app)
        contexts.append(ctx)
        return app

    yield factory
    for ctx in reversed(contexts):
        await ctx.__aexit__(None, None, None)


@pytest.fixture
async def db_app(app_factory: AppFactory) -> FastAPI:
    return await app_factory()


@pytest.fixture
async def db_client(db_app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with new_client(db_app) as c:
        yield c


async def register(
    client: AsyncClient, email: str = "alice@example.com", password: str = DEFAULT_PASSWORD
) -> dict[str, Any]:
    response = await client.post(
        "/api/v1/auth/register", json={"email": email, "password": password}
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


@pytest.fixture
async def user_client(db_app: FastAPI) -> AsyncIterator[AsyncClient]:
    """A signed-in client for alice@example.com."""
    async with new_client(db_app) as c:
        await register(c)
        yield c


@pytest.fixture
async def other_client(db_app: FastAPI) -> AsyncIterator[AsyncClient]:
    """A second signed-in user (mallory) used for authorization/IDOR tests."""
    async with new_client(db_app) as c:
        await register(c, "mallory@example.com")
        yield c
