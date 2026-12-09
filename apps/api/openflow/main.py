"""FastAPI application entrypoint, security middleware, and lifespan management."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from openflow import __version__
from openflow.api import (
    credentials,
    executions,
    extensions,
    nodes,
    notifications,
    templates,
    variables,
    webhooks,
    workflows,
)
from openflow.api import (
    settings as settings_api,
)
from openflow.api.deps import configure_auth
from openflow.config import get_settings
from openflow.database import create_all_tables, dispose_db_engine, init_db_engine
from openflow.engine import get_workflow_engine
from openflow.nodes.registry import get_registry
from openflow.scheduler import get_scheduler
from openflow.security import InMemoryRateLimiter


def create_app() -> FastAPI:
    cfg = get_settings()
    rate_limiter = InMemoryRateLimiter(max_requests=cfg.rate_limit_per_minute, window_seconds=60.0)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        configure_auth()
        init_db_engine()
        await create_all_tables()
        get_registry()
        await get_workflow_engine().recover_interrupted_executions()
        await get_scheduler().start()
        try:
            yield
        finally:
            get_scheduler().stop()
            await dispose_db_engine()

    app = FastAPI(
        title="OpenFlow API",
        description="Lightweight, local-first, privacy-first workflow automation platform.",
        version=__version__,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def security_and_limits_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
        # 1. Request body size limit
        content_len = request.headers.get("content-length")
        if content_len:
            try:
                if int(content_len) > cfg.max_request_body_bytes:
                    return JSONResponse(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        content={"detail": "Request payload exceeds configured size limit."},
                    )
            except ValueError:
                pass

        # 2. Rate limiting per client IP
        client_ip = request.client.host if request.client else "local"
        if not rate_limiter.check(client_ip):
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Rate limit exceeded. Try again shortly."},
            )

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    app.include_router(settings_api.router)
    app.include_router(workflows.router)
    app.include_router(executions.router)
    app.include_router(nodes.router)
    app.include_router(credentials.router)
    app.include_router(variables.router)
    app.include_router(templates.router)
    app.include_router(webhooks.router)
    app.include_router(extensions.router)
    app.include_router(notifications.router)

    return app


app = create_app()
