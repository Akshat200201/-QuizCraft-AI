from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel

from app.core.errors import NotFoundError, register_exception_handlers
from app.core.middleware import RequestContextMiddleware


class _Body(BaseModel):
    password: str
    count: int


@pytest.fixture
async def error_client() -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)

    @app.get("/app-error")
    async def app_error() -> None:
        raise NotFoundError("Quiz not found.")

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("db password=hunter2 leaked in message")

    @app.post("/validate")
    async def validate(body: _Body) -> dict[str, str]:
        return {"ok": "yes"}

    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://t") as client:
        yield client


async def test_app_error_maps_to_status_and_code(error_client: AsyncClient) -> None:
    response = await error_client.get("/app-error")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert response.json()["error"]["message"] == "Quiz not found."


async def test_unhandled_error_is_generic(error_client: AsyncClient) -> None:
    response = await error_client.get("/boom")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "hunter2" not in response.text


async def test_validation_error_does_not_echo_input(error_client: AsyncClient) -> None:
    response = await error_client.post(
        "/validate", json={"password": "my-secret-pass", "count": "not-a-number"}
    )
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["details"][0]["loc"] == ["body", "count"]
    assert "my-secret-pass" not in response.text
    assert "not-a-number" not in response.text
