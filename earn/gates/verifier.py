"""Independent, fail-closed verification for bounty candidates.

A GitHub label, displayed dollar amount, or platform name is discovery evidence
only. This module requires structured platform evidence for funding and an
explicit country + payout-rail declaration before unlocking a solver.
"""
from __future__ import annotations

import base64
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

POLICY_FILES = (
    "CONTRIBUTING.md",
    "AGENTS.md",
    "CLAUDE.md",
    ".github/PULL_REQUEST_TEMPLATE.md",
)
AI_BAN_PATTERNS = (
    r"\bno[\s-]ai\b",
    r"\bai[\s-]generated\b.{0,100}\b(not allowed|prohibited|closed|banned)\b",
    r"\bdo not submit ai\b",
    r"\bhuman[\s-]only\b",
    r"\bno (?:llm|large language model)s?\b",
    r"\b(?:llm|large language model)s? (?:are )?(?:not allowed|prohibited|banned)\b",
)
AI_ALLOW_PATTERNS = (
    r"\b(?:ai|llm|large language model)(?:-assisted)? contributions? (?:are )?(?:allowed|permitted|welcome)\b",
    r"\b(?:allowed|permitted|welcome) to use (?:ai|llms?|large language models?)\b",
)
GITHUB_API = "https://api.github.com"


def _github_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "Apex-AI-Verification-Gate",
    }
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _read_json(url: str, opener=urllib.request.urlopen) -> Any:
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "Apex-AI-Verification-Gate"},
    )
    with opener(req, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def _repo_parts(repo: str) -> tuple[str, str] | None:
    parts = str(repo or "").strip("/").split("/")
    if len(parts) != 2 or not all(re.fullmatch(r"[A-Za-z0-9_.-]+", p) for p in parts):
        return None
    return parts[0], parts[1]


def check_repo_ai_policy(repo: str, fetch=None) -> tuple[str, str]:
    """Scan known policy files; absence or ambiguous wording remains UNVERIFIED."""
    parts = _repo_parts(repo)
    if not parts:
        return "UNVERIFIED", "Invalid repository identifier."
    owner, name = parts
    fetch = fetch or _fetch_policy_file
    found = 0
    explicit_allow = False

    for path in POLICY_FILES:
        try:
            content = fetch(owner, name, path)
        except FileNotFoundError:
            continue
        except Exception as exc:
            return "UNVERIFIED", f"Could not read {path}: {type(exc).__name__}"
        if content is None:
            continue
        found += 1
        text = str(content).lower()
        for pattern in AI_BAN_PATTERNS:
            if re.search(pattern, text, re.I | re.S):
                return "BLOCKED", f"Explicit AI restriction found in {path}."
        if any(re.search(pattern, text, re.I | re.S) for pattern in AI_ALLOW_PATTERNS):
            explicit_allow = True

    if explicit_allow:
        return "ALLOWED", "An explicit AI-permission statement was found in repository policy."
    if found:
        return "UNVERIFIED", "Policy files were scanned; no explicit AI ban or permission was found."
    return "UNVERIFIED", "No supported policy files were found; AI permission is unknown."


def _fetch_policy_file(owner: str, repo: str, path: str) -> str | None:
    url = f"{GITHUB_API}/repos/{owner}/{repo}/contents/{urllib.parse.quote(path, safe='/')}"
    req = urllib.request.Request(url, headers=_github_headers())
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise FileNotFoundError(path) from exc
        raise
    if not isinstance(data, dict) or data.get("type") != "file":
        return None
    if data.get("encoding") == "base64":
        return base64.b64decode(data.get("content", "")).decode("utf-8", errors="replace")
    return str(data.get("content", ""))


def verify_funding_and_rail(lead: dict, fetch_json=None) -> tuple[str, str, float]:
    """Require structured escrow evidence; never infer from HTML or platform name."""
    url = str(lead.get("verification_url") or lead.get("escrow_url") or "").strip()
    if not url.startswith("https://"):
        return "UNVERIFIED", "UNVERIFIED_PAYOUT_RAIL", 0.0
    host = urllib.parse.urlparse(url).hostname or ""
    platform = str(lead.get("platform", "")).lower()
    allowed_hosts = {
        "algora": ("algora.io", "www.algora.io", "api.algora.io"),
        "issuehunt": ("issuehunt.io", "www.issuehunt.io", "api.issuehunt.io"),
    }
    if platform not in allowed_hosts or host not in allowed_hosts[platform]:
        return "UNVERIFIED", "UNVERIFIED_PAYOUT_RAIL", 0.0

    try:
        metadata = (fetch_json or _read_json)(url)
    except Exception:
        return "UNVERIFIED", "UNVERIFIED_PAYOUT_RAIL", 0.0
    if not isinstance(metadata, dict):
        return "UNVERIFIED", "UNVERIFIED_PAYOUT_RAIL", 0.0

    status = str(metadata.get("status", "")).lower()
    escrow_status = str(metadata.get("escrow_status", "")).lower()
    funded = metadata.get("funded") is True or escrow_status in {"funded", "locked", "escrowed"}
    if status not in {"open", "active"} or not funded:
        return "UNVERIFIED", "UNVERIFIED_PAYOUT_RAIL", 0.0

    try:
        amount = float(metadata.get("amount_usd", 0))
    except (TypeError, ValueError):
        amount = 0.0
    if amount <= 0:
        return "UNVERIFIED", "UNVERIFIED_PAYOUT_RAIL", 0.0

    countries = metadata.get("eligible_countries")
    rails = metadata.get("payout_rails")
    if not isinstance(countries, list) or not isinstance(rails, list):
        return "FUNDING_VERIFIED", "UNVERIFIED_PAYOUT_RAIL", amount
    country_ok = any(str(x).upper() in {"PK", "PAKISTAN"} for x in countries)
    rail_ok = any(str(x).lower() in {"usdc", "crypto", "base_usdc"} for x in rails)
    payout = "ELIGIBLE_CRYPTO_OR_GLOBAL_RAIL" if country_ok and rail_ok else "UNVERIFIED_PAYOUT_RAIL"
    return "FUNDING_VERIFIED", payout, amount


def evaluate_lead(lead: dict, fetch_json=None, policy_fetch=None) -> dict:
    """Evaluate all independent gates. Only explicit positive evidence unlocks."""
    funding, payout, amount = verify_funding_and_rail(lead, fetch_json=fetch_json)
    ai_status, ai_reason = check_repo_ai_policy(lead.get("repo", ""), fetch=policy_fetch)
    ready = (
        funding == "FUNDING_VERIFIED"
        and payout == "ELIGIBLE_CRYPTO_OR_GLOBAL_RAIL"
        and ai_status == "ALLOWED"
    )
    return {
        **lead,
        "verified_amount_usd": amount,
        "funding_status": funding,
        "pakistan_eligibility": payout,
        "ai_permission": ai_status,
        "ai_policy_note": ai_reason,
        "ready_for_solver": ready,
        "verified_at": datetime.now(timezone.utc).isoformat(),
    }
