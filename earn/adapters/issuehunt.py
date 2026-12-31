"""Conservative IssueHunt/GitHub bounty discovery.

GitHub issue text is discovery evidence only. This adapter deliberately does not
infer escrow, payout availability in Pakistan, or permission to use AI from a
label, amount, or IssueHunt URL.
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
USER_AGENT = "Apex-AI-IssueHunt-Scout"
MAX_RESULTS = 30
MIN_USD = 10.0
MAX_USD = 10_000.0
SEARCH_QUERY = 'is:issue is:open (issuehunt OR bounty) no:assignee'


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


def _amount_usd(issue: dict[str, Any]) -> float | None:
    """Extract a candidate amount from title/labels only; never funding proof."""
    text = " ".join(
        [str(issue.get("title", ""))]
        + [str(label.get("name", "")) for label in issue.get("labels", [])]
    )
    matches = re.findall(r"\$\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", text)
    if not matches:
        return None
    try:
        value = float(matches[0].replace(",", ""))
    except ValueError:
        return None
    return value if MIN_USD <= value <= MAX_USD else None


def discover_issuehunt(fetch=_get_json) -> list[dict[str, Any]]:
    """Return open candidate issues with eligibility and funding unverified."""
    query = urllib.parse.urlencode({
        "q": SEARCH_QUERY, "sort": "updated", "order": "desc",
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
            str(label.get("name", "")) for label in item.get("labels", [])
            if isinstance(label, dict)
        ]
        evidence_text = " ".join([
            str(item.get("title", "")), *labels, str(item.get("body") or "")
        ])
        if not re.search(r"issue\s*hunt|issuehunt", evidence_text, re.I):
            continue
        repo = str(item.get("repository_url", "")).removeprefix(f"{API}/repos/")
        if not repo or "/" not in repo:
            continue

        leads.append({
            "task_id": f"issuehunt-{item.get('id')}",
            "platform": "issuehunt",
            "repo": repo,
            "issue_number": int(item["number"]),
            "title": str(item.get("title", ""))[:300],
            "url": html_url,
            "candidate_amount_usd": _amount_usd(item),
            "funding_status": "UNVERIFIED",
            "pakistan_eligibility": "UNVERIFIED",
            "ai_permission": "UNVERIFIED",
            "execution_status": "DISCOVERED_ONLY",
            "evidence": {
                "source": "GitHub public issue search",
                "labels": labels,
                "issue_updated_at": item.get("updated_at"),
                "issuehunt_reference_found": True,
            },
            "discovered_at": datetime.now(timezone.utc).isoformat(),
        })
    return leads
