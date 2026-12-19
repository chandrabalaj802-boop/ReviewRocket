"""GitHub webhook receiver with HMAC signature verification and background review execution."""

import json
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Repo
from app.services.review_engine import run_pr_review
from app.services.security import verify_github_signature

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhook", tags=["webhook"])


@router.post("/github", status_code=status.HTTP_202_ACCEPTED)
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Verify X-Hub-Signature-256 and trigger automated PR review in the background."""
    raw_body = await request.body()
    signature = request.headers.get("X-Hub-Signature-256")

    if not verify_github_signature(raw_body, signature):
        logger.warning("Rejected GitHub webhook with invalid or missing signature.")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature.",
        )

    event_type = request.headers.get("X-GitHub-Event", "").lower()

    if event_type == "ping":
        return {"status": "ok", "message": "Webhook verified by ReviewRocket."}

    if event_type != "pull_request":
        return {"status": "ignored", "event": event_type}

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed JSON payload.",
        )

    action = str(payload.get("action", "")).lower()
    if action not in ("opened", "synchronize"):
        return {"status": "ignored", "action": action}

    gh_repo = payload.get("repository") or {}
    pr = payload.get("pull_request") or {}
    github_repo_id = gh_repo.get("id")
    full_name = gh_repo.get("full_name")

    if not github_repo_id or not pr.get("number"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing repository or pull_request fields.",
        )

    # Trigger reviews for every enabled repo registration matching this GitHub repo
    matched_repos = (
        db.query(Repo)
        .filter(
            Repo.reviews_enabled.is_(True),
            (Repo.github_repo_id == int(github_repo_id)) | (Repo.full_name == full_name),
        )
        .all()
    )

    if not matched_repos:
        logger.info("No enabled ReviewRocket repo found for %s.", full_name)
        return {"status": "ignored", "reason": "repo_not_enabled"}

    pr_number = int(pr["number"])
    pr_title = str(pr.get("title") or f"PR #{pr_number}")
    pr_url = str(pr.get("html_url") or "")
    pr_author = str((pr.get("user") or {}).get("login") or "unknown")
    head = pr.get("head") or {}
    head_sha = str(head.get("sha") or "")
    branch = str(head.get("ref") or "")

    for repo in matched_repos:
        background_tasks.add_task(
            run_pr_review,
            repo_db_id=repo.id,
            pr_number=pr_number,
            pr_title=pr_title,
            pr_url=pr_url,
            pr_author=pr_author,
            head_sha=head_sha,
            branch=branch,
        )

    return {
        "status": "queued",
        "repo": full_name,
        "pr_number": pr_number,
        "action": action,
    }
