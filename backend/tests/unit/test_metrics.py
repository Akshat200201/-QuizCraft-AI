from httpx import AsyncClient

from app.core.metrics import metrics, record_generation
from app.main import create_app
from tests.conftest import UNREACHABLE_DB, make_settings, new_client


async def test_metrics_endpoint_uses_route_templates(client: AsyncClient) -> None:
    metrics.reset()
    await client.get("/health/live")
    await client.get("/api/v1/quizzes/00000000-0000-0000-0000-000000000000")
    record_generation("completed", input_tokens=10, output_tokens=5)
    body = (await client.get("/metrics")).text
    assert 'route="/health/live"' in body
    assert 'route="/api/v1/quizzes/{quiz_id}"' in body
    assert "00000000-0000" not in body
    assert 'llm_tokens_total{direction="input"} 10' in body
    assert 'generation_jobs_total{code="",outcome="completed"} 1' in body


async def test_metrics_token_and_disable() -> None:
    app = create_app(make_settings(UNREACHABLE_DB, metrics_token="s3cret-token"))
    async with app.router.lifespan_context(app), new_client(app) as c:
        assert (await c.get("/metrics")).status_code == 401
        ok = await c.get("/metrics", headers={"Authorization": "Bearer s3cret-token"})
        assert ok.status_code == 200
    app = create_app(make_settings(UNREACHABLE_DB, metrics_enabled=False))
    async with app.router.lifespan_context(app), new_client(app) as c:
        assert (await c.get("/metrics")).status_code == 404
