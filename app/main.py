"""FastAPI Main Application Entry Point.

Features:
- OpenAPI / Swagger documentation at `/docs` and ReDoc at `/redoc`
- Cross-Origin Resource Sharing (CORS) middleware
- Global Exception Handlers ensuring sensitive credentials are never leaked
- Health, Keys (BYOK), and Video Pipeline routing
"""

from contextlib import asynccontextmanager
import logging
import os
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.security import KeyManager, SecurityError
from app.services.github_parser import GitHubParserError
from app.services.scriptwriter import ScriptwriterError

# Configure root logger
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("repocast.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler for application startup and shutdown."""
    settings = get_settings()
    logger.info("Initializing %s in [%s] environment...", settings.PROJECT_NAME, settings.ENVIRONMENT)

    # Validate output storage directory
    os.makedirs(settings.STORAGE_DIR, exist_ok=True)
    logger.info("Storage directory initialized at: %s", os.path.abspath(settings.STORAGE_DIR))

    # Audit encryption key status
    try:
        KeyManager.get_cipher()
        logger.info("MASTER_ENCRYPTION_KEY loaded successfully. BYOK encryption active.")
    except Exception as exc:
        logger.warning(
            "MASTER_ENCRYPTION_KEY not configured or invalid: %s. Set in .env for production BYOK.",
            str(exc),
        )

    yield

    logger.info("Shutting down %s...", settings.PROJECT_NAME)


def create_application() -> FastAPI:
    """Factory function to construct configured FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="repo-cast-engine API",
        description=(
            "API-first, modular automated promo video generation engine that converts "
            "GitHub repositories into structured video production pipelines "
            "(Visuals -> Dynamic Text Overlay -> Voice Synthesis -> Half-Video Talking Avatar Lip-Sync)."
        ),
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # CORS Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS if settings.CORS_ORIGINS else ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Global Exception Handlers
    @app.exception_handler(SecurityError)
    async def security_exception_handler(request: Request, exc: SecurityError):
        logger.error("Security exception: %s", str(exc))
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "SecurityError", "detail": str(exc)},
        )

    @app.exception_handler(GitHubParserError)
    async def github_parser_exception_handler(request: Request, exc: GitHubParserError):
        logger.error("GitHub Parser exception: %s", str(exc))
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "GitHubParserError", "detail": str(exc)},
        )

    @app.exception_handler(ScriptwriterError)
    async def scriptwriter_exception_handler(request: Request, exc: ScriptwriterError):
        logger.error("Scriptwriter exception: %s", str(exc))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "ScriptwriterError", "detail": str(exc)},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled server error: %s", str(exc))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "InternalServerError", "detail": "An unexpected error occurred."},
        )

    # Register API v1 routes
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    return app


app = create_application()
