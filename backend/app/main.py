"""FastAPI application factory."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.metrics import router as metrics_router
from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import REQUEST_ID_HEADER, RequestContextMiddleware
from app.core.rate_limit import RateLimiter
from app.db.session import create_engine, create_session_factory
from app.services.context import ServiceContext
from app.services.documents import recover_interrupted_documents
from app.services.generation import recover_interrupted_jobs
from app.storage.local import LocalFileStorage
from app.workers.runner import BackgroundRunner

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_json)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine(settings)
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        ctx = ServiceContext(
            settings=settings,
            session_factory=app.state.session_factory,
            runner=BackgroundRunner(settings.generation_max_concurrency),
            storage=LocalFileStorage(settings.local_storage_path),
        )
        app.state.ctx = ctx
        logger.info("startup", extra={"app_env": settings.app_env})
        try:
            recovered = await recover_interrupted_jobs(ctx)
            if recovered:
                logger.warning("interrupted_jobs_recovered", extra={"count": recovered})
            recovered_docs = await recover_interrupted_documents(ctx)
            if recovered_docs:
                logger.warning("interrupted_documents_recovered", extra={"count": recovered_docs})
        except Exception as exc:  # DB may be down at boot; readiness will report it.
            logger.warning("job_recovery_skipped", extra={"error_type": type(exc).__name__})
        try:
            yield
        finally:
            await ctx.runner.shutdown()
            await engine.dispose()
            logger.info("shutdown")

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url=None,
        openapi_url=f"{settings.api_v1_prefix}/openapi.json" if settings.docs_enabled else None,
    )
    app.state.settings = settings
    app.state.rate_limiter = RateLimiter(enabled=settings.rate_limit_enabled)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Request-ID", "X-CSRF-Token", "Idempotency-Key"],
        expose_headers=[REQUEST_ID_HEADER],
    )
    # Added last so it is outermost: every response (including CORS/errors) gets an ID.
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(metrics_router)
    app.include_router(api_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
