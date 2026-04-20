"""
app/main.py
────────────
FastAPI application entry point.

Startup sequence
----------------
1. Load settings from environment / .env file.
2. Initialise Loguru logger.
3. Create database tables (if they don't exist).
4. Create the FastAPI app instance.
5. Register ``MonitorMiddleware`` (observability layer).
6. Include the ``/api/v1/chat`` and ``/api/v1/admin`` routers.
7. Warm up the Agent and RAG engine (optional, on first request otherwise).

Run
---
    uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import admin as admin_router
from app.api.v1 import chat as chat_router
from app.core.config import get_settings
from app.infrastructure.logger import logger, setup_logger
from app.middleware.monitor import MonitorMiddleware


# ---------------------------------------------------------------------------
# Lifespan (startup / shutdown hooks)
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Run initialisation code at startup and cleanup at shutdown."""
    settings = get_settings()

    # 1. Configure the global logger first so all subsequent logs are captured.
    setup_logger(log_level=settings.log_level)

    logger.info(
        "Starting {name} v{version}",
        name=settings.app_name,
        version=settings.app_version,
    )

    # 2. Initialise the database (create tables if they don't exist).
    try:
        from app.infrastructure.database import init_db  # noqa: PLC0415

        await init_db()
    except Exception as exc:  # pragma: no cover
        logger.warning(
            "Database init skipped | reason={err}", err=exc
        )

    # 3. Warm up the RAG index so the first request is not slow.
    #    Comment this out if you prefer lazy initialisation.
    try:
        from app.services.rag_service import setup_query_engine  # noqa: PLC0415

        setup_query_engine()
    except Exception as exc:  # pragma: no cover
        logger.warning(
            "RAG warm-up skipped | reason={err}", err=exc
        )

    # 4. Warm up the LangChain agent (builds the executor once).
    try:
        from app.services.agent_service import get_agent_executor  # noqa: PLC0415

        get_agent_executor()
    except Exception as exc:  # pragma: no cover
        logger.warning(
            "Agent warm-up skipped | reason={err}", err=exc
        )

    logger.info(
        "Application ready — auth_mode={mode} | listening for requests.",
        mode=settings.auth_mode,
    )

    yield  # ← application is running

    # Shutdown: dispose database connections
    try:
        from app.infrastructure.database import close_db  # noqa: PLC0415

        await close_db()
    except Exception as exc:  # pragma: no cover
        logger.warning("Database close error | reason={err}", err=exc)

    logger.info("Application shutting down.")


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Agentic Rag Framework powered by LangChain (Agent) "
            "and LlamaIndex (RAG).  Supports SSO/JWT and API-Key auth."
        ),
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # ── Middleware ────────────────────────────────────────────────────────
    # IMPORTANT: Starlette applies middleware in reverse order.
    # Register MonitorMiddleware *after* CORSMiddleware so it wraps
    # the full request lifecycle.

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],   # tighten in production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_middleware(MonitorMiddleware)

    # ── Routers ───────────────────────────────────────────────────────────
    API_PREFIX = "/api/v1"

    app.include_router(chat_router.router, prefix=API_PREFIX)
    app.include_router(admin_router.router, prefix=API_PREFIX)

    # ── Root endpoint (quick sanity check, no auth) ───────────────────────
    @app.get("/", include_in_schema=False)
    async def root() -> JSONResponse:
        return JSONResponse(
            {
                "name": settings.app_name,
                "version": settings.app_version,
                "auth_mode": settings.auth_mode,
                "status": "ok",
                "docs": "/docs",
            }
        )

    return app


# ---------------------------------------------------------------------------
# ASGI entry point
# ---------------------------------------------------------------------------

app = create_app()
