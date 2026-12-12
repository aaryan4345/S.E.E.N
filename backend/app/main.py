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
from app.ai.errors import AIError
from app.ai.gemini import GeminiProvider
from app.ai.provider import LLMProvider
from app.api.routes import analysis, chats, people, system
from app.api.routes import ask as ask_routes
from app.api.routes import groups as group_routes
from app.api.routes import universes as universe_routes
from app.api.routes import visuals as visual_routes
from app.api.routes import wrapped as wrapped_routes
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging, log_fields
from app.core.middleware import RequestContextMiddleware
from app.core.rate_limit import RateLimitConfig, RateLimitMiddleware
from app.db.migrate import upgrade_to_head
from app.db.session import Database
from app.jobs.runner import JobRunner
from app.pipeline.group import GROUP_JOB, PAIR_JOB, GroupStage
from app.pipeline.intelligence import JOB_KIND, IntelligenceConfig, IntelligenceStage
from app.pipeline.profile import PROFILE_JOB, ROASTS_JOB, ProfileSettings, ProfileStage
from app.pipeline.universe import UNIVERSE_JOB, UniverseStage
from app.pipeline.visuals import VISUAL_JOB, VisualStage
from app.pipeline.wrapped import WRAPPED_JOB, WrappedStage
from app.services.ai_telemetry import make_db_recorder
from app.services.retention import run_retention_sweeper

logger = logging.getLogger("app")


def _build_provider(settings: Settings, db: Database) -> LLMProvider | None:
    try:
        return GeminiProvider.from_settings(settings, recorder=make_db_recorder(db, settings))
    except AIError:
        return None  # not configured: AI features report "unavailable", never fake results


def create_app(
    settings: Settings | None = None, *, ai_provider: LLMProvider | None = None
) -> FastAPI:
    """``ai_provider`` overrides the Gemini provider (tests inject a labelled test double)."""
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
        runner: JobRunner = app.state.job_runner
        await runner.start()
        yield
        await runner.stop()
        sweeper.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await sweeper
        app.state.db.engine.dispose()

    is_prod = settings.app_env.value == "production"
    app = FastAPI(
        title="S.E.E.N. API",
        version=__version__,
        lifespan=lifespan,
        docs_url=None if is_prod else "/api/docs",
        redoc_url=None,
        openapi_url=None if is_prod else "/api/openapi.json",
    )
    app.state.settings = settings
    app.state.db = Database(settings)
    app.state.ai_provider = (
        ai_provider if ai_provider is not None else _build_provider(settings, app.state.db)
    )
    stage = IntelligenceStage(
        app.state.db, app.state.ai_provider, IntelligenceConfig.from_settings(settings)
    )
    profiles = ProfileStage(
        app.state.db, app.state.ai_provider, ProfileSettings.from_settings(settings)
    )
    group_stage = GroupStage(app.state.db, app.state.ai_provider, settings)
    universe_stage = UniverseStage(app.state.db, app.state.ai_provider, settings)
    visual_stage = VisualStage(app.state.db, app.state.ai_provider, settings)
    wrapped_stage = WrappedStage(app.state.db, app.state.ai_provider, settings)
    app.state.job_runner = JobRunner(
        app.state.db,
        {
            JOB_KIND: stage.run,
            PROFILE_JOB: profiles.run_profile,
            ROASTS_JOB: profiles.run_roasts,
            GROUP_JOB: group_stage.run,
            PAIR_JOB: group_stage.run_pair,
            UNIVERSE_JOB: universe_stage.run,
            VISUAL_JOB: visual_stage.run,
            WRAPPED_JOB: wrapped_stage.run,
        },
        concurrency=settings.job_concurrency,
    )

    register_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "X-Request-ID", "X-File-Name"],
    )
    if settings.rate_limit_enabled:
        # Added before RequestContextMiddleware so it runs inside it (429s carry a request ID).
        app.add_middleware(
            RateLimitMiddleware,
            config=RateLimitConfig(
                uploads_per_hour=settings.rate_limit_uploads_per_hour,
                ai_requests_per_hour=settings.rate_limit_ai_per_hour,
                requests_per_minute=settings.rate_limit_requests_per_minute,
                ip_multiplier=settings.rate_limit_ip_multiplier,
                trusted_proxy_hops=settings.trusted_proxy_hops,
                cookie_name=settings.session_cookie_name,
            ),
        )
    app.add_middleware(RequestContextMiddleware)
    app.include_router(system.router, prefix="/api")
    app.include_router(chats.router, prefix="/api")
    app.include_router(analysis.router, prefix="/api")
    app.include_router(people.router, prefix="/api")
    app.include_router(group_routes.router, prefix="/api")
    app.include_router(universe_routes.router, prefix="/api")
    app.include_router(visual_routes.router, prefix="/api")
    app.include_router(wrapped_routes.router, prefix="/api")
    app.include_router(ask_routes.router, prefix="/api")
    return app
