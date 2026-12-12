"""FastAPI application factory."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.routes import chats, system
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging, log_fields
from app.core.middleware import RequestContextMiddleware
from app.db.migrate import upgrade_to_head
from app.db.session import Database
from app.services.retention import run_retention_sweeper

logger = logging.getLogger("app")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if settings.auto_migrate:
            upgrade_to_head(settings.resolved_database_url)
        logger.info(
            "startup",
            extra=log_fields(
                environment=settings.app_env.value, ai_configured=settings.ai_configured
            ),
        )
        sweeper = asyncio.create_task(
            run_retention_sweeper(app.state.db, settings.retention_sweep_minutes * 60)
        )
        yield
        sweeper.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await sweeper
        app.state.db.engine.dispose()

    is_prod = settings.app_env.value == "production"
    app = FastAPI(
        title="Your Chat Universe API",
        version=__version__,
        lifespan=lifespan,
        docs_url=None if is_prod else "/api/docs",
        redoc_url=None,
        openapi_url=None if is_prod else "/api/openapi.json",
    )
    app.state.settings = settings
    app.state.db = Database(settings)

    register_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "X-Request-ID", "X-File-Name"],
    )
    app.add_middleware(RequestContextMiddleware)
    app.include_router(system.router, prefix="/api")
    app.include_router(chats.router, prefix="/api")
    return app
