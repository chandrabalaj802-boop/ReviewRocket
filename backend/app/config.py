"""Application configuration loaded from environment variables."""

import os
from functools import lru_cache
from dotenv import load_dotenv

# Load backend/.env if present (never commits real secrets)
load_dotenv()


class AppConfig:
    """Centralized configuration sourced strictly from environment variables."""

    def __init__(self) -> None:
        raw_db_url = os.getenv("DATABASE_URL", "").strip()
        # Normalize legacy postgres:// scheme for SQLAlchemy 2.x compatibility
        if raw_db_url.startswith("postgres://"):
            raw_db_url = raw_db_url.replace("postgres://", "postgresql://", 1)

        self.database_url: str = raw_db_url
        self.github_client_id: str = os.getenv("GITHUB_CLIENT_ID", "").strip()
        self.github_client_secret: str = os.getenv("GITHUB_CLIENT_SECRET", "").strip()
        self.github_webhook_secret: str = os.getenv("GITHUB_WEBHOOK_SECRET", "").strip()
        self.gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
        self.gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
        self.jwt_secret: str = os.getenv("JWT_SECRET", "").strip()
        self.frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:5173").strip().rstrip("/")
        self.backend_url: str = os.getenv("BACKEND_URL", "http://localhost:8000").strip().rstrip("/")

        # Cookie security automatically enables HTTPS-only flag in production
        self.cookie_secure: bool = self.backend_url.startswith("https://")
        self.jwt_algorithm: str = "HS256"
        self.jwt_expire_hours: int = 24 * 7  # 7 days
        self.auth_cookie_name: str = "reviewrocket_session"
        self.oauth_state_cookie_name: str = "reviewrocket_oauth_state"

    def is_postgres_configured(self) -> bool:
        """Return True if DATABASE_URL looks like a real Postgres connection string."""
        return bool(self.database_url) and self.database_url.startswith(("postgresql://", "postgresql+"))


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    """Return cached configuration instance."""
    return AppConfig()
