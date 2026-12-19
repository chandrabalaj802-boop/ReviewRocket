"""Authenticated REST API routes for ReviewRocket dashboard, repos, reviews, and settings."""

import logging
from collections import defaultdict
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Issue, Repo, Review, Settings, User
from app.models.models import DEFAULT_ENABLED_LANGUAGES
from app.services.github_service import (
    create_pr_webhook,
    delete_pr_webhook,
    fetch_repo_by_id,
    list_user_repos,
)
from app.services.security import decrypt_token, get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["api"])

VALID_THRESHOLDS = {"high", "high+medium"}
VALID_LANGUAGES = {"python", "java", "c", "javascript", "other"}


class SettingsUpdatePayload(BaseModel):
    """Validated payload for PUT /api/settings."""

    severity_threshold: str = Field(..., description="'high' or 'high+medium'")
    max_issues_per_file: int = Field(..., ge=1, le=20)
    enabled_languages: List[str] = Field(..., min_length=1)


def _get_or_create_settings(db: Session, user: User) -> Settings:
    """Return the user's settings row, creating defaults if absent."""
    settings = db.query(Settings).filter(Settings.user_id == user.id).first()
    if not settings:
        settings = Settings(
            user_id=user.id,
            severity_threshold="high+medium",
            max_issues_per_file=5,
            enabled_languages=list(DEFAULT_ENABLED_LANGUAGES),
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


def _serialize_review_summary(review: Review) -> Dict[str, Any]:
    """Serialize a Review row for list/table views."""
    return {
        "id": review.id,
        "repo_id": review.repo_id,
        "repo_name": review.repo.full_name if review.repo else "unknown",
        "pr_number": review.pr_number,
        "title": review.title,
        "pr_url": review.pr_url,
        "author": review.author,
        "branch": review.branch,
        "score": review.score,
        "languages": review.languages or [],
        "high_count": review.high_count,
        "medium_count": review.medium_count,
        "issue_count": review.high_count + review.medium_count,
        "files_reviewed": review.files_reviewed,
        "files_skipped": review.files_skipped,
        "status": review.status,
        "created_at": review.created_at.isoformat() if review.created_at else None,
    }


@router.get("/me")
async def get_me(user: User = Depends(get_current_user)):
    """Return the authenticated user's public profile (never returns GitHub token)."""
    return {
        "id": user.id,
        "github_id": user.github_id,
        "username": user.username,
        "name": user.name,
        "email": user.email,
        "avatar": user.avatar,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


@router.get("/repos")
async def get_repos(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List the user's GitHub repositories merged with ReviewRocket enabled state."""
    token = decrypt_token(user.github_token)
    try:
        gh_repos = await list_user_repos(token)
    except httpx.HTTPStatusError as exc:
        logger.warning("GitHub API error listing repos: %s", exc.response.status_code)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to fetch repositories from GitHub. Try signing in again.",
        )
    except httpx.HTTPError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to reach GitHub API.",
        )

    existing_map = {
        r.github_repo_id: r
        for r in db.query(Repo).filter(Repo.user_id == user.id).all()
    }

    result = []
    for gr in gh_repos:
        gh_id = int(gr["id"])
        db_repo = existing_map.get(gh_id)
        permissions = gr.get("permissions") or {}
        result.append(
            {
                "id": gh_id,
                "db_id": db_repo.id if db_repo else None,
                "owner": (gr.get("owner") or {}).get("login", ""),
                "name": gr.get("name", ""),
                "full_name": gr.get("full_name", ""),
                "description": gr.get("description"),
                "language": gr.get("language"),
                "default_branch": gr.get("default_branch", "main"),
                "is_private": bool(gr.get("private", False)),
                "html_url": gr.get("html_url"),
                "can_admin": bool(permissions.get("admin", True)),
                "reviews_enabled": bool(db_repo.reviews_enabled) if db_repo else False,
                "webhook_id": db_repo.webhook_id if db_repo else None,
                "updated_at": gr.get("updated_at"),
            }
        )

    return {"repos": result}


@router.post("/repos/{repo_id}/enable")
async def enable_repo(
    repo_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Enable automated PR reviews for a repo by creating a GitHub pull_request webhook."""
    token = decrypt_token(user.github_token)

    # Support lookup by GitHub repo ID (primary) or internal DB ID
    db_repo = (
        db.query(Repo)
        .filter(
            Repo.user_id == user.id,
            (Repo.github_repo_id == repo_id) | (Repo.id == repo_id),
        )
        .first()
    )

    try:
        gh_repo = await fetch_repo_by_id(token, db_repo.github_repo_id if db_repo else repo_id)
    except httpx.HTTPError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found or inaccessible with your GitHub account.",
        )

    owner = (gh_repo.get("owner") or {}).get("login", "")
    name = gh_repo.get("name", "")
    full_name = gh_repo.get("full_name", f"{owner}/{name}")
    github_repo_id = int(gh_repo["id"])

    try:
        webhook_id = await create_pr_webhook(token, owner, name)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    if db_repo:
        db_repo.owner = owner
        db_repo.name = name
        db_repo.full_name = full_name
        db_repo.description = gh_repo.get("description")
        db_repo.language = gh_repo.get("language")
        db_repo.default_branch = gh_repo.get("default_branch", "main")
        db_repo.is_private = bool(gh_repo.get("private", False))
        db_repo.html_url = gh_repo.get("html_url")
        db_repo.reviews_enabled = True
        db_repo.webhook_id = webhook_id
    else:
        db_repo = Repo(
            user_id=user.id,
            github_repo_id=github_repo_id,
            owner=owner,
            name=name,
            full_name=full_name,
            description=gh_repo.get("description"),
            language=gh_repo.get("language"),
            default_branch=gh_repo.get("default_branch", "main"),
            is_private=bool(gh_repo.get("private", False)),
            html_url=gh_repo.get("html_url"),
            reviews_enabled=True,
            webhook_id=webhook_id,
        )
        db.add(db_repo)

    db.commit()
    db.refresh(db_repo)

    return {
        "id": db_repo.github_repo_id,
        "db_id": db_repo.id,
        "full_name": db_repo.full_name,
        "reviews_enabled": True,
        "webhook_id": db_repo.webhook_id,
    }


@router.post("/repos/{repo_id}/disable")
async def disable_repo(
    repo_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Disable automated PR reviews for a repo by removing its GitHub webhook."""
    db_repo = (
        db.query(Repo)
        .filter(
            Repo.user_id == user.id,
            (Repo.github_repo_id == repo_id) | (Repo.id == repo_id),
        )
        .first()
    )
    if not db_repo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository is not currently connected.",
        )

    if db_repo.webhook_id:
        token = decrypt_token(user.github_token)
        try:
            await delete_pr_webhook(token, db_repo.owner, db_repo.name, db_repo.webhook_id)
        except RuntimeError as exc:
            logger.warning("Webhook deletion warning for %s: %s", db_repo.full_name, exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            )

    db_repo.reviews_enabled = False
    db_repo.webhook_id = None
    db.commit()

    return {
        "id": db_repo.github_repo_id,
        "db_id": db_repo.id,
        "full_name": db_repo.full_name,
        "reviews_enabled": False,
        "webhook_id": None,
    }


@router.get("/reviews")
async def get_reviews(
    repo: Optional[str] = Query(default=None, description="Filter by repository full_name"),
    language: Optional[str] = Query(default=None, description="Filter by language key"),
    severity: Optional[str] = Query(default=None, description="Filter by 'high' or 'medium'"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List reviews for the authenticated user with optional repo, language, and severity filters."""
    query = (
        db.query(Review)
        .options(joinedload(Review.repo))
        .filter(Review.user_id == user.id)
        .order_by(desc(Review.created_at))
    )

    if repo:
        query = query.join(Repo).filter(Repo.full_name == repo)
    if severity == "high":
        query = query.filter(Review.high_count > 0)
    elif severity == "medium":
        query = query.filter(Review.medium_count > 0)

    reviews = query.all()

    if language:
        lang_lower = language.lower()
        reviews = [
            r for r in reviews if lang_lower in [str(l).lower() for l in (r.languages or [])]
        ]

    # Collect available filter options from all user reviews
    all_reviews = (
        db.query(Review)
        .options(joinedload(Review.repo))
        .filter(Review.user_id == user.id)
        .all()
    )
    repo_options = sorted({r.repo.full_name for r in all_reviews if r.repo})
    language_options = sorted(
        {str(lang).lower() for r in all_reviews for lang in (r.languages or [])}
    )

    return {
        "reviews": [_serialize_review_summary(r) for r in reviews],
        "filters": {
            "repos": repo_options,
            "languages": language_options,
        },
    }


@router.get("/reviews/{review_id}")
async def get_review_detail(
    review_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return full details for a single review including Top 3 fixes and issues grouped by file."""
    review = (
        db.query(Review)
        .options(joinedload(Review.repo), joinedload(Review.issues))
        .filter(Review.id == review_id, Review.user_id == user.id)
        .first()
    )
    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review not found.",
        )

    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    sorted_issues = sorted(
        review.issues,
        key=lambda i: (i.file, 0 if i.severity == "high" else 1, i.id),
    )
    for item in sorted_issues:
        grouped[item.file].append(
            {
                "id": item.id,
                "file": item.file,
                "line_hint": item.line_hint,
                "severity": item.severity,
                "language": item.language,
                "issue": item.issue,
                "fix": item.fix,
            }
        )

    detail = _serialize_review_summary(review)
    detail.update(
        {
            "head_sha": review.head_sha,
            "top_fixes": review.top_fixes or [],
            "error_message": review.error_message,
            "issues_by_file": [
                {"file": filename, "issues": items}
                for filename, items in grouped.items()
            ],
        }
    )
    return detail


@router.get("/stats")
async def get_stats(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return dashboard Core Metrics and score-over-time trend."""
    reviews = (
        db.query(Review)
        .options(joinedload(Review.repo))
        .filter(Review.user_id == user.id)
        .order_by(desc(Review.created_at))
        .all()
    )

    completed = [r for r in reviews if r.status == "completed"]
    total_prs = len(reviews)
    avg_score = round(sum(r.score for r in completed) / len(completed), 1) if completed else 0
    high_issues = sum(r.high_count for r in reviews)
    repos_connected = (
        db.query(Repo)
        .filter(Repo.user_id == user.id, Repo.reviews_enabled.is_(True))
        .count()
    )

    # Chronological trend (last 20 completed reviews)
    trend_source = list(reversed(completed[:20]))
    score_trend = [
        {
            "id": r.id,
            "label": f"#{r.pr_number}",
            "date": r.created_at.strftime("%b %d") if r.created_at else "",
            "iso_date": r.created_at.isoformat() if r.created_at else "",
            "score": r.score,
            "pr_number": r.pr_number,
            "repo_name": r.repo.full_name if r.repo else "unknown",
        }
        for r in trend_source
    ]

    return {
        "total_prs_reviewed": total_prs,
        "average_score": avg_score,
        "high_severity_issues": high_issues,
        "repos_connected": repos_connected,
        "score_trend": score_trend,
        "recent_reviews": [_serialize_review_summary(r) for r in reviews[:8]],
    }


@router.get("/settings")
async def get_settings(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return the authenticated user's review settings."""
    settings = _get_or_create_settings(db, user)
    return {
        "severity_threshold": settings.severity_threshold,
        "max_issues_per_file": settings.max_issues_per_file,
        "enabled_languages": settings.enabled_languages or list(DEFAULT_ENABLED_LANGUAGES),
        "updated_at": settings.updated_at.isoformat() if settings.updated_at else None,
    }


@router.put("/settings")
async def update_settings(
    payload: SettingsUpdatePayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update the authenticated user's review settings."""
    if payload.severity_threshold not in VALID_THRESHOLDS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="severity_threshold must be 'high' or 'high+medium'.",
        )

    cleaned_langs = sorted(
        {lang.strip().lower() for lang in payload.enabled_languages if lang.strip().lower() in VALID_LANGUAGES}
    )
    if not cleaned_langs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select at least one valid language.",
        )

    settings = _get_or_create_settings(db, user)
    settings.severity_threshold = payload.severity_threshold
    settings.max_issues_per_file = payload.max_issues_per_file
    settings.enabled_languages = cleaned_langs
    db.commit()
    db.refresh(settings)

    return {
        "severity_threshold": settings.severity_threshold,
        "max_issues_per_file": settings.max_issues_per_file,
        "enabled_languages": settings.enabled_languages,
        "updated_at": settings.updated_at.isoformat() if settings.updated_at else None,
    }
