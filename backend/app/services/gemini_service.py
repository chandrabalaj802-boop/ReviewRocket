"""Google Gemini AI code review service using google-genai SDK."""

import json
import logging
import os
import re
import time
from typing import Any, Dict, List

from google import genai
from google.genai import types

from app.config import get_config

logger = logging.getLogger(__name__)

# Extension -> canonical language key
EXTENSION_LANGUAGE_MAP: Dict[str, str] = {
    ".py": "python",
    ".pyi": "python",
    ".java": "java",
    ".c": "c",
    ".h": "c",
    ".cpp": "c",
    ".cc": "c",
    ".cxx": "c",
    ".hpp": "c",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "javascript",
    ".tsx": "javascript",
}

LANGUAGE_PROMPTS: Dict[str, str] = {
    "python": (
        "Focus on Python-specific quality and security:\n"
        "- PEP8/readability issues that hurt maintainability (keep it high-signal, no nitpicks)\n"
        "- Unused imports or dead variables introduced in the diff\n"
        "- Bare/swallowed exceptions or missing error handling\n"
        "- Security flaws (eval/exec, SQL injection, command injection, pickle, hardcoded secrets)"
    ),
    "java": (
        "Focus on Java-specific quality and security:\n"
        "- OOP design flaws and encapsulation/contract bugs\n"
        "- Missing null checks and NullPointerException risks\n"
        "- Resource leaks (streams, connections, readers not closed via try-with-resources)\n"
        "- Concurrency bugs and security issues (SQL injection, insecure deserialization)"
    ),
    "c": (
        "Focus on C/C++-specific safety and correctness:\n"
        "- Memory leaks (missing free/delete, lost allocations on error paths)\n"
        "- Buffer overflows (unsafe strcpy, strcat, sprintf, unchecked indexing)\n"
        "- Null/dangling/uninitialized pointers and use-after-free bugs\n"
        "- Integer overflows and undefined behavior"
    ),
    "javascript": (
        "Focus on JavaScript/TypeScript/React-specific quality and security:\n"
        "- Async/await bugs, race conditions, and unhandled promise rejections\n"
        "- React hooks misuse (missing dependencies, conditional hooks, stale closures, infinite re-renders)\n"
        "- Security vulnerabilities (XSS, dangerouslySetInnerHTML, eval, prototype pollution, secrets)\n"
        "- Leftover console.log statements or debug code introduced in the diff"
    ),
    "other": (
        "Focus on high-signal software engineering issues:\n"
        "- Correctness bugs, edge-case crashes, and logic errors\n"
        "- Security vulnerabilities and exposed secrets\n"
        "- Error handling gaps and resource leaks\n"
        "- Avoid trivial style nitpicks"
    ),
}

RATE_LIMIT_MARKERS = ("429", "resource_exhausted", "rate limit", "quota", "too many requests", "503")


def detect_language(filename: str) -> str:
    """Detect normalized language category from a filename extension."""
    _, ext = os.path.splitext(filename.lower())
    return EXTENSION_LANGUAGE_MAP.get(ext, "other")


def _strip_code_fences(raw_text: str) -> str:
    """Remove surrounding markdown ```json ... ``` code fences if present."""
    text = raw_text.strip()
    fence_match = re.match(r"^```(?:json)?\s*([\s\S]*?)\s*```$", text, re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    return text


def parse_issues_json(raw_text: str) -> List[Dict[str, str]]:
    """Safely parse Gemini JSON output into a normalized list of issue dicts."""
    if not raw_text or not raw_text.strip():
        return []

    cleaned = _strip_code_fences(raw_text)

    # Attempt direct parse first; fallback to extracting the first JSON array span
    parsed: Any = None
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("[")
        end = cleaned.rfind("]")
        if start != -1 and end > start:
            try:
                parsed = json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                logger.warning("Failed to parse extracted JSON array from Gemini response.")
                return []
        else:
            logger.warning("No JSON array found in Gemini response.")
            return []

    if not isinstance(parsed, list):
        return []

    normalized: List[Dict[str, str]] = []
    for item in parsed:
        if not isinstance(item, dict):
            continue
        severity = str(item.get("severity", "")).strip().lower()
        if severity not in ("high", "medium"):
            continue
        issue_text = str(item.get("issue", "")).strip()
        fix_text = str(item.get("fix", "")).strip()
        line_hint = str(item.get("line_hint", "")).strip() or "diff"
        if not issue_text or not fix_text:
            continue
        normalized.append(
            {
                "severity": severity,
                "line_hint": line_hint[:120],
                "issue": issue_text,
                "fix": fix_text,
            }
        )
    return normalized


def _is_retryable_error(exc: Exception) -> bool:
    """Detect free-tier rate limit or transient Gemini API errors."""
    msg = str(exc).lower()
    return any(marker in msg for marker in RATE_LIMIT_MARKERS)


def _create_client() -> genai.Client:
    """Initialize google-genai client from GEMINI_API_KEY env var."""
    api_key = get_config().gemini_api_key
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is not configured.")
    return genai.Client(api_key=api_key)


def _call_gemini_with_retry(prompt: str, max_attempts: int = 4) -> str:
    """Call Gemini with exponential backoff on rate limits."""
    config = get_config()
    client = _create_client()
    model_name = config.gemini_model

    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    response_mime_type="application/json",
                ),
            )
            return response.text or ""
        except Exception as exc:
            last_exc = exc
            if _is_retryable_error(exc) and attempt < max_attempts:
                delay = min(30.0, (2 ** attempt) + (attempt * 0.5))
                logger.warning(
                    "Gemini rate limit/transient error (attempt %s/%s). Retrying in %.1fs.",
                    attempt,
                    max_attempts,
                    delay,
                )
                time.sleep(delay)
                continue
            break

    logger.error("Gemini request failed after %s attempt(s): %s", max_attempts, type(last_exc).__name__)
    raise RuntimeError(f"Gemini API call failed: {last_exc}")


def review_file_patch(
    filename: str,
    patch: str,
    language: str,
    max_issues: int = 5,
    severity_threshold: str = "high+medium",
) -> List[Dict[str, str]]:
    """Review a single file diff using a language-specific Gemini prompt."""
    focus = LANGUAGE_PROMPTS.get(language, LANGUAGE_PROMPTS["other"])
    allowed_sev = (
        '"high" only' if severity_threshold == "high" else '"high" or "medium"'
    )

    prompt = (
        "You are ReviewRocket, a senior code reviewer.\n"
        "Review ONLY the added/modified lines in the git diff below.\n"
        "Be concise, practical, and avoid noisy or speculative comments.\n\n"
        f"File: {filename}\n"
        f"Language category: {language}\n"
        f"{focus}\n\n"
        f"Report ONLY {allowed_sev} severity issues (at most {max_issues} issues).\n"
        "Severity guide:\n"
        '- "high": real bugs, crashes, memory/resource leaks, security holes, data loss\n'
        '- "medium": likely edge-case bugs, misuse of APIs/hooks, poor error handling, unused imports, leftover debug logs\n\n'
        "Return ONLY a valid JSON array with NO markdown fences and NO extra commentary:\n"
        '[{"severity":"high|medium","line_hint":"line or hunk ref","issue":"brief explanation","fix":"concrete suggested fix"}]\n'
        "If there are no meaningful issues, return [].\n\n"
        "Git diff:\n"
        f"{patch}\n"
    )

    try:
        raw = _call_gemini_with_retry(prompt)
        return parse_issues_json(raw)
    except Exception:
        logger.warning("Skipping file review result for %s due to Gemini failure.", filename)
        return []


def _fallback_top_fixes(issues: List[Dict[str, str]]) -> List[str]:
    """Deterministic fallback for Top 3 fixes if Gemini summary call fails."""
    if not issues:
        return ["No critical or medium issues found — PR looks clean!"]
    ordered = sorted(issues, key=lambda i: 0 if i.get("severity") == "high" else 1)
    top: List[str] = []
    for item in ordered[:3]:
        icon = "🔴" if item.get("severity") == "high" else "🟡"
        file_name = item.get("file", "unknown")
        top.append(f"{icon} [{file_name}] {item.get('fix', item.get('issue', ''))}")
    return top


def generate_top_three_fixes(issues: List[Dict[str, str]], pr_title: str) -> List[str]:
    """Generate a concise Top 3 Fixes summary using Gemini with safe fallback."""
    if not issues:
        return ["No high or medium issues detected — ready for human review!"]

    # Send compact list of up to 15 highest-priority findings
    ordered = sorted(issues, key=lambda i: 0 if i.get("severity") == "high" else 1)[:15]
    compact = [
        {
            "severity": i.get("severity"),
            "file": i.get("file"),
            "issue": i.get("issue"),
            "fix": i.get("fix"),
        }
        for i in ordered
    ]

    prompt = (
        f"You are summarizing a code review for PR: {pr_title}\n"
        "From the findings below, produce up to 3 concise, actionable top-priority fixes "
        "a developer should make first.\n"
        "Return ONLY a JSON array of 1 to 3 short strings (each under 160 chars), no markdown fences:\n"
        '["Fix 1...", "Fix 2...", "Fix 3..."]\n\n'
        f"Findings:\n{json.dumps(compact)}\n"
    )

    try:
        raw = _call_gemini_with_retry(prompt, max_attempts=3)
        cleaned = _strip_code_fences(raw)
        parsed = json.loads(cleaned)
        if isinstance(parsed, list):
            items = [str(x).strip() for x in parsed if str(x).strip()][:3]
            if items:
                return items
    except Exception:
        logger.warning("Using deterministic fallback for Top 3 fixes summary.")

    return _fallback_top_fixes(issues)
