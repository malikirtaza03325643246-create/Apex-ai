"""Conservative Algora bounty discovery from public GitHub issue signals.

Algora's public bounty label is a discovery hint, not proof of escrow,
payout availability, or permission to use AI. All such gates stay closed
until independently verified from authoritative platform evidence.
"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

API = "https://api.github.com"
USER_AGENT = "Apex-AI-Algora-Scout"
MAX_RESULTS = 50
MIN_USD = 10.0
MAX_USD = 10_000.0
SEARCH_QUERY = 'is:issue is:open label:"💎 Bounty" no:assignee'
AI_PROHIBITED = re.compile(
    r"\b(no[- ]ai|no artificial intelligence|do not use ai|don't use ai|"
    r"human[- ]only|must be completed by a human|no automated agents|"
    r"no bots|no automation|ai[- ]generated prs? (?:are )?closed)\b",
    re.I,
)


def _headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": USER_AGENT,
    }
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _get_json(url: str, opener=urllib.request.urlopen) -> Any:
    req = urllib.request.Request(url, headers=_headers())
    with opener(req, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def _candidate_amount_usd(issue: dict[str, Any]) -> float | None:
    """Parse a display hint only. This value is never treated as funded escrow."""
    labels = issue.get("labels") or []
    text = " ".join(
        [str(issue.get("title", ""))]
        + [str(label.get("name", "")) for label in labels if isinstance(label, dict)]
    )
    matches = re.findall(r"\$\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", text)
    if not matches:
        return None
    try:
        value = float(matches[0].replace(",", ""))
    except (TypeError, ValueError):
        return None
    return value if MIN_USD <= value <= MAX_USD else None


def discover_algora(fetch=_get_json) -> list[dict[str, Any]]:
    """Return open Algora-labelled GitHub issues; never claim funding or eligibility."""
    query = urllib.parse.urlencode({
        "q": SEARCH_QUERY,
        "sort": "updated",
        "order": "desc",
        "per_page": str(MAX_RESULTS),
    })
    payload = fetch(f"{API}/search/issues?{query}")
    items = payload.get("items", []) if isinstance(payload, dict) else []
    leads: list[dict[str, Any]] = []

    for item in items:
        if not isinstance(item, dict) or item.get("pull_request"):
            continue
        if item.get("state") != "open" or item.get("assignee") or item.get("assignees"):
            continue
        html_url = str(item.get("html_url", ""))
        if not html_url.startswith("https://github.com/"):
            continue
        labels = [
            str(label.get("name", ""))
            for label in item.get("labels", [])
            if isinstance(label, dict)
        ]
        if not any(label.casefold() in {"💎 bounty", "bounty"} for label in labels):
            continue

        policy_text = " ".join([
            str(item.get("title", "")),
            str(item.get("body") or ""),
            *labels,
        ])
        policy_blocked = bool(AI_PROHIBITED.search(policy_text))
        repo = str(item.get("repository_url", "")).removeprefix(f"{API}/repos/")
        if not repo or "/" not in repo:
            continue

        leads.append({
            "task_id": f"algora-{item.get('id')}",
            "platform": "algora",
            "repo": repo,
            "issue_number": int(item["number"]),
            "title": str(item.get("title", ""))[:300],
            "url": html_url,
            "candidate_amount_usd": _candidate_amount_usd(item),
            "funding_status": "UNVERIFIED",
            "pakistan_eligibility": "UNVERIFIED",
            "ai_permission": "BLOCKED" if policy_blocked else "UNVERIFIED",
            "execution_status": "REJECTED_POLICY" if policy_blocked else "DISCOVERED_ONLY",
            "evidence": {
                "source": "GitHub public issue search",
                "labels": labels,
                "issue_updated_at": item.get("updated_at"),
                "algora_bounty_label_found": True,
                "explicit_ai_prohibition_found": policy_blocked,
                "funding_not_verified": True,
                "pakistan_payout_not_verified": True,
            },
            "discovered_at": datetime.now(timezone.utc).isoformat(),
        })
    return leads
