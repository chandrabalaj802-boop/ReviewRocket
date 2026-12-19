"""GitHub API client built with httpx (never logs access tokens)."""

import logging
from typing import Any, Dict, List, Optional
import httpx

from app.config import get_config

logger = logging.getLogger(__name__)

GITHUB_API_BASE = "https://api.github.com"
GITHUB_OAUTH_AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
GITHUB_OAUTH_TOKEN_URL = "https://github.com/login/oauth/access_token"


def _auth_headers(token: str) -> Dict[str, str]:
    """Build standard GitHub REST API headers without exposing token in logs."""
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def build_oauth_redirect_url(state: str) -> str:
    """Return the GitHub OAuth authorization URL."""
    config = get_config()
    params = {
        "client_id": config.github_client_id,
        "redirect_uri": f"{config.backend_url}/auth/github/callback",
        "scope": "read:user user:email repo admin:repo_hook",
        "state": state,
    }
    return str(httpx.URL(GITHUB_OAUTH_AUTHORIZE_URL, params=params))


async def exchange_code_for_token(code: str) -> str:
    """Exchange a GitHub OAuth authorization code for an access token."""
    config = get_config()
    payload = {
        "client_id": config.github_client_id,
        "client_secret": config.github_client_secret,
        "code": code,
        "redirect_uri": f"{config.backend_url}/auth/github/callback",
    }
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            GITHUB_OAUTH_TOKEN_URL,
            json=payload,
            headers={"Accept": "application/json"},
        )
        resp.raise_for_status()
        data = resp.json()

    token = data.get("access_token")
    if not token:
        error_desc = data.get("error_description") or data.get("error") or "Missing access_token"
        raise RuntimeError(f"GitHub OAuth token exchange failed: {error_desc}")
    return token


async def fetch_github_user(token: str) -> Dict[str, Any]:
    """Fetch the authenticated user's GitHub profile."""
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(f"{GITHUB_API_BASE}/user", headers=_auth_headers(token))
        resp.raise_for_status()
        user_data = resp.json()

        # Attempt to retrieve primary verified email if profile email is private
        if not user_data.get("email"):
            try:
                emails_resp = await client.get(
                    f"{GITHUB_API_BASE}/user/emails", headers=_auth_headers(token)
                )
                if emails_resp.status_code == 200:
                    emails = emails_resp.json()
                    primary = next(
                        (e.get("email") for e in emails if e.get("primary") and e.get("verified")),
                        None,
                    )
                    if primary:
                        user_data["email"] = primary
            except httpx.HTTPError:
                logger.warning("Could not fetch secondary GitHub email list.")

    return user_data


async def list_user_repos(token: str) -> List[Dict[str, Any]]:
    """List up to 200 repositories accessible to the authenticated user."""
    repos: List[Dict[str, Any]] = []
    async with httpx.AsyncClient(timeout=25.0) as client:
        for page in (1, 2):
            resp = await client.get(
                f"{GITHUB_API_BASE}/user/repos",
                headers=_auth_headers(token),
                params={
                    "sort": "updated",
                    "direction": "desc",
                    "per_page": 100,
                    "page": page,
                    "affiliation": "owner,collaborator,organization_member",
                },
            )
            resp.raise_for_status()
            batch = resp.json()
            if not isinstance(batch, list) or not batch:
                break
            repos.extend(batch)
            if len(batch) < 100:
                break
    return repos


async def fetch_repo_by_id(token: str, github_repo_id: int) -> Dict[str, Any]:
    """Fetch a single GitHub repository by its numeric ID."""
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(
            f"{GITHUB_API_BASE}/repositories/{github_repo_id}",
            headers=_auth_headers(token),
        )
        resp.raise_for_status()
        return resp.json()


async def create_pr_webhook(token: str, owner: str, repo_name: str) -> int:
    """Create a GitHub webhook for pull_request events and return its ID."""
    config = get_config()
    if not config.github_webhook_secret:
        raise RuntimeError("GITHUB_WEBHOOK_SECRET is not configured on the backend.")

    webhook_url = f"{config.backend_url}/webhook/github"
    payload = {
        "name": "web",
        "active": True,
        "events": ["pull_request"],
        "config": {
            "url": webhook_url,
            "content_type": "json",
            "secret": config.github_webhook_secret,
            "insecure_ssl": "0",
        },
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            f"{GITHUB_API_BASE}/repos/{owner}/{repo_name}/hooks",
            headers=_auth_headers(token),
            json=payload,
        )
        if resp.status_code in (200, 201):
            return int(resp.json()["id"])

        # If a webhook pointing to the same URL already exists, reuse its ID
        if resp.status_code == 422:
            existing_id = await _find_existing_webhook_id(client, token, owner, repo_name, webhook_url)
            if existing_id is not None:
                return existing_id

        detail = resp.text[:300]
        raise RuntimeError(
            f"GitHub webhook creation failed ({resp.status_code}): {detail}"
        )


async def _find_existing_webhook_id(
    client: httpx.AsyncClient, token: str, owner: str, repo_name: str, webhook_url: str
) -> Optional[int]:
    """Look up an existing ReviewRocket webhook matching our callback URL."""
    resp = await client.get(
        f"{GITHUB_API_BASE}/repos/{owner}/{repo_name}/hooks",
        headers=_auth_headers(token),
    )
    if resp.status_code != 200:
        return None
    for hook in resp.json():
        hook_url = (hook.get("config") or {}).get("url", "")
        if hook_url.rstrip("/") == webhook_url.rstrip("/"):
            return int(hook["id"])
    return None


async def delete_pr_webhook(token: str, owner: str, repo_name: str, webhook_id: int) -> None:
    """Delete a GitHub webhook by ID (ignores 404 if already removed manually)."""
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.delete(
            f"{GITHUB_API_BASE}/repos/{owner}/{repo_name}/hooks/{webhook_id}",
            headers=_auth_headers(token),
        )
        if resp.status_code in (200, 204, 404):
            return
        raise RuntimeError(
            f"GitHub webhook deletion failed ({resp.status_code}): {resp.text[:300]}"
        )


def fetch_pr_files_sync(token: str, owner: str, repo_name: str, pr_number: int) -> List[Dict[str, Any]]:
    """Fetch changed files for a pull request synchronously (for background tasks)."""
    files: List[Dict[str, Any]] = []
    with httpx.Client(timeout=30.0) as client:
        for page in range(1, 6):  # Up to 500 changed files per PR
            resp = client.get(
                f"{GITHUB_API_BASE}/repos/{owner}/{repo_name}/pulls/{pr_number}/files",
                headers=_auth_headers(token),
                params={"per_page": 100, "page": page},
            )
            resp.raise_for_status()
            batch = resp.json()
            if not isinstance(batch, list) or not batch:
                break
            files.extend(batch)
            if len(batch) < 100:
                break
    return files


def post_pr_comment_sync(token: str, owner: str, repo_name: str, pr_number: int, body: str) -> None:
    """Post a consolidated markdown review comment on a GitHub pull request."""
    with httpx.Client(timeout=25.0) as client:
        resp = client.post(
            f"{GITHUB_API_BASE}/repos/{owner}/{repo_name}/issues/{pr_number}/comments",
            headers=_auth_headers(token),
            json={"body": body},
        )
        resp.raise_for_status()
