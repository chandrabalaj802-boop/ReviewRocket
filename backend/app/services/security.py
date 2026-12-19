"""Security utilities: JWT auth cookies, token encryption, and webhook HMAC verification."""

import base64
import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.config import get_config
from app.database import get_db
from app.models import User


def _get_jwt_secret() -> str:
    """Return JWT_SECRET or fail loudly if missing."""
    secret = get_config().jwt_secret
    if not secret:
        raise RuntimeError("JWT_SECRET environment variable is not configured.")
    return secret


def _get_fernet() -> Fernet:
    """Derive a stable Fernet key from JWT_SECRET to encrypt GitHub tokens at rest."""
    digest = hashlib.sha256(_get_jwt_secret().encode("utf-8")).digest()
    fernet_key = base64.urlsafe_b64encode(digest)
    return Fernet(fernet_key)


def encrypt_token(raw_token: str) -> str:
    """Encrypt a GitHub access token before storing it in Postgres."""
    if not raw_token:
        raise ValueError("Cannot encrypt an empty token.")
    return _get_fernet().encrypt(raw_token.encode("utf-8")).decode("utf-8")


def decrypt_token(encrypted_token: str) -> str:
    """Decrypt a stored GitHub access token for outbound API requests."""
    try:
        return _get_fernet().decrypt(encrypted_token.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError) as exc:
        raise RuntimeError("Failed to decrypt stored GitHub token. Check JWT_SECRET.") from exc


def create_access_token(user_id: int, username: str) -> str:
    """Create a signed JWT session token."""
    config = get_config()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "username": username,
        "iat": now,
        "exp": now + timedelta(hours=config.jwt_expire_hours),
    }
    return jwt.encode(payload, _get_jwt_secret(), algorithm=config.jwt_algorithm)


def decode_access_token(token: str) -> Optional[dict]:
    """Decode and validate a JWT token, returning None if invalid or expired."""
    config = get_config()
    try:
        return jwt.decode(token, _get_jwt_secret(), algorithms=[config.jwt_algorithm])
    except jwt.PyJWTError:
        return None


def set_auth_cookie(response: Response, token: str) -> None:
    """Set the httpOnly JWT authentication cookie."""
    config = get_config()
    response.set_cookie(
        key=config.auth_cookie_name,
        value=token,
        httponly=True,
        secure=config.cookie_secure,
        samesite="lax",
        max_age=config.jwt_expire_hours * 3600,
        path="/",
    )


def clear_auth_cookie(response: Response) -> None:
    """Remove the JWT authentication cookie."""
    config = get_config()
    response.delete_cookie(
        key=config.auth_cookie_name,
        path="/",
        httponly=True,
        secure=config.cookie_secure,
        samesite="lax",
    )


def verify_github_signature(payload_body: bytes, signature_header: Optional[str]) -> bool:
    """Verify X-Hub-Signature-256 HMAC header using constant-time comparison."""
    secret = get_config().github_webhook_secret
    if not secret or not signature_header:
        return False
    if not signature_header.startswith("sha256="):
        return False

    expected = "sha256=" + hmac.new(
        secret.encode("utf-8"), payload_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    """FastAPI dependency returning the authenticated User from the httpOnly cookie."""
    config = get_config()
    token = request.cookies.get(config.auth_cookie_name)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in with GitHub.",
        )

    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid. Please sign in again.",
        )

    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid session token.",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
        )
    return user
