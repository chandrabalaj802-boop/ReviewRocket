"""GitHub OAuth authentication routes with httpOnly JWT session cookie."""

import logging
import secrets
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.config import get_config
from app.database import get_db
from app.models import Settings, User
from app.models.models import DEFAULT_ENABLED_LANGUAGES
from app.services.github_service import (
    build_oauth_redirect_url,
    exchange_code_for_token,
    fetch_github_user,
)
from app.services.security import (
    clear_auth_cookie,
    create_access_token,
    encrypt_token,
    set_auth_cookie,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/github/login")
async def github_login():
    """Redirect the browser to GitHub's OAuth authorization page."""
    config = get_config()
    if not config.github_client_id or not config.github_client_secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="GitHub OAuth is not configured. Set GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET.",
        )

    state = secrets.token_urlsafe(32)
    auth_url = build_oauth_redirect_url(state)
    response = RedirectResponse(url=auth_url, status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        key=config.oauth_state_cookie_name,
        value=state,
        httponly=True,
        secure=config.cookie_secure,
        samesite="lax",
        max_age=600,
        path="/",
    )
    return response


@router.get("/github/callback")
async def github_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
):
    """Handle GitHub OAuth callback: upsert user, encrypt token, set JWT cookie, redirect to login animation."""
    config = get_config()

    if error:
        return RedirectResponse(
            url=f"{config.frontend_url}/login?error={quote(error)}",
            status_code=status.HTTP_302_FOUND,
        )

    saved_state = request.cookies.get(config.oauth_state_cookie_name)
    if not code or not state or not saved_state or not secrets.compare_digest(state, saved_state):
        return RedirectResponse(
            url=f"{config.frontend_url}/login?error=invalid_oauth_state",
            status_code=status.HTTP_302_FOUND,
        )

    try:
        github_token = await exchange_code_for_token(code)
        gh_user = await fetch_github_user(github_token)

        github_id = int(gh_user["id"])
        username = str(gh_user["login"])
        name = gh_user.get("name")
        email = gh_user.get("email")
        avatar = gh_user.get("avatar_url")
        encrypted_token = encrypt_token(github_token)

        user = db.query(User).filter(User.github_id == github_id).first()
        if user:
            user.username = username
            user.name = name
            user.email = email
            user.avatar = avatar
            user.github_token = encrypted_token
        else:
            user = User(
                github_id=github_id,
                username=username,
                name=name,
                email=email,
                avatar=avatar,
                github_token=encrypted_token,
            )
            db.add(user)
            db.flush()
            # Provision default review preferences for new users
            db.add(
                Settings(
                    user_id=user.id,
                    severity_threshold="high+medium",
                    max_issues_per_file=5,
                    enabled_languages=list(DEFAULT_ENABLED_LANGUAGES),
                )
            )

        db.commit()
        db.refresh(user)

        jwt_token = create_access_token(user_id=user.id, username=user.username)
        # Redirect to /login?auth=success so the rocket launch animation plays before entering /dashboard
        response = RedirectResponse(
            url=f"{config.frontend_url}/login?auth=success",
            status_code=status.HTTP_302_FOUND,
        )
        set_auth_cookie(response, jwt_token)
        response.delete_cookie(key=config.oauth_state_cookie_name, path="/")
        return response

    except Exception as exc:
        db.rollback()
        logger.error("GitHub OAuth callback failed: %s", type(exc).__name__)
        return RedirectResponse(
            url=f"{config.frontend_url}/login?error=oauth_failed",
            status_code=status.HTTP_302_FOUND,
        )


@router.post("/logout")
async def logout(response: Response):
    """Clear the httpOnly JWT session cookie."""
    clear_auth_cookie(response)
    return {"status": "logged_out"}
