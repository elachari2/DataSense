"""FastAPI entry point exposing DataSense data engineering, NL2SQL, and semantic services."""

from __future__ import annotations

import logging
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.routers import assistant, auth, conversations, datasets, health, semantic

logger = logging.getLogger(__name__)


def _parse_cors_origins() -> list[str]:
    raw = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000,http://localhost:8080",
    )
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def create_app() -> FastAPI:
    app = FastAPI(
        title="DataSense API",
        description=(
            "API REST pour l'ingestion, le profilage, l'exploration paginée, "
            "le NL2SQL sécurisé via Gemini/SQLGlot et la recherche sémantique pgvector."
        ),
        version=health.APP_VERSION,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_parse_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "Unhandled API error on %s %s: %s",
            request.method,
            request.url.path,
            type(exc).__name__,
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "Une erreur interne est survenue côté serveur."},
        )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(datasets.router)
    app.include_router(conversations.router)
    app.include_router(assistant.router)
    app.include_router(semantic.router)
    return app


app = create_app()
