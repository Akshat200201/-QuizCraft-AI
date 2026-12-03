"""Database-backed tests. Run with TEST_DATABASE_URL pointing at a disposable Postgres."""

import asyncio
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

pytestmark = pytest.mark.db

BACKEND_ROOT = Path(__file__).resolve().parents[2]


def _alembic_config(database_url: str) -> Config:
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", database_url)
    return cfg


async def test_readiness_ok_with_reachable_database(db_client: AsyncClient) -> None:
    response = await db_client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"database": "ok"}}


def _head_revision() -> str:
    from alembic.script import ScriptDirectory

    head = ScriptDirectory.from_config(_alembic_config("unused")).get_current_head()
    assert head is not None
    return head


async def _current_revision(database_url: str) -> str | None:
    engine = create_async_engine(database_url)
    try:
        async with engine.connect() as conn:
            exists = await conn.scalar(text("SELECT to_regclass('alembic_version') IS NOT NULL"))
            if not exists:
                return None
            version = await conn.scalar(text("SELECT version_num FROM alembic_version"))
            return str(version) if version is not None else None
    finally:
        await engine.dispose()


async def test_migrations_upgrade_and_downgrade_round_trip(test_database_url: str) -> None:
    cfg = _alembic_config(test_database_url)
    # Alembic's env.py runs its own event loop, so execute it in a worker thread.
    await asyncio.to_thread(command.downgrade, cfg, "base")
    assert await _current_revision(test_database_url) is None

    await asyncio.to_thread(command.upgrade, cfg, "head")
    assert await _current_revision(test_database_url) == _head_revision()

    await asyncio.to_thread(command.downgrade, cfg, "base")
    assert await _current_revision(test_database_url) is None

    await asyncio.to_thread(command.upgrade, cfg, "head")
