"""ReviewRocket FastAPI application entrypoint."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_config
from app.database import init_db
from app.routers import api, auth, webhook

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Create Postgres tables on startup when DATABASE_URL is configured."""
    config = get_config()
    if config.is_postgres_configured():
        try:
            init_db()
        except Exception as exc:
            logger.error("Failed to initialize database on startup: %s", exc)
    else:
        logger.warning(
            "DATABASE_URL is not configured with a PostgreSQL URL yet. "
            "Fill in backend/.env before making authenticated requests."
        )
    yield


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    config = get_config()
    application = FastAPI(
        title="ReviewRocket API",
        description="Automated AI Code Review Bot for GitHub Pull Requests powered by Google Gemini.",
        version="1.0.0",
        lifespan=lifespan,
    )

    # Allow frontend origin with httpOnly credentials cookie
    allowed_origins = [config.frontend_url]
    if "localhost" in config.frontend_url:
        # Convenience for Vite 127.0.0.1 vs localhost local dev
        alt = config.frontend_url.replace("localhost", "127.0.0.1")
        if alt not in allowed_origins:
            allowed_origins.append(alt)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Hub-Signature-256"],
    )

    application.include_router(auth.router)
    application.include_router(api.router)
    application.include_router(webhook.router)

    @application.get("/health", tags=["health"])
    async def health_check():
        return {
            "status": "ok",
            "service": "ReviewRocket",
            "database_configured": config.is_postgres_configured(),
            "gemini_model": config.gemini_model,
        }

    return application


app = create_app()
