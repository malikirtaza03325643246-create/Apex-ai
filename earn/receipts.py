"""Read-only tracking for externally submitted GitHub PRs and Base USDC receipts.

A merged pull request is not proof that a bounty was awarded. A payment is
verified only from a successful, sufficiently confirmed Base USDC transfer
into the configured public wallet address.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Callable

GITHUB_API = "https://api.github.com"


def _get_json(url: str, opener=urllib.request.urlopen) -> Any:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Apex-AI-Receipt-Tracker",
        },
    )
    with opener(req, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def parse_pr_url(value: str) -> tuple[str, str, int] | None:
    """Accept only a canonical public github.com owner/repo/pull/number URL."""
    try:
        parsed = urllib.parse.urlparse(str(value or "").strip())
        parts = parsed.path.strip("/").split("/")
        if (parsed.scheme != "https" or parsed.hostname != "github.com"
                or len(parts) != 4 or parts[2] != "pull"
                or not re.fullmatch(r"[A-Za-z0-9_.-]+", parts[0])
                or not re.fullmatch(r"[A-Za-z0-9_.-]+", parts[1])
                or not parts[3].isdigit()):
            return None
        return parts[0], parts[1], int(parts[3])
    except (TypeError, ValueError):
        return None


def inspect_pull_request(pr_url: str, fetch_json: Callable[[str], Any] | None = None) -> dict:
    """Read current PR state and CI check conclusions without changing GitHub."""
    parsed = parse_pr_url(pr_url)
    result = {
        "pr_url": str(pr_url or ""),
        "submission_status": "UNVERIFIED",
        "merged": False,
        "merged_at": None,
        "checks_status": "UNKNOWN",
        "head_sha": "",
        "reason": "",
    }
    if not parsed:
        result["reason"] = "PR URL must be https://github.com/OWNER/REPO/pull/NUMBER."
        return result

    owner, repo, number = parsed
    get = fetch_json or _get_json
    try:
        pr = get(f"{GITHUB_API}/repos/{owner}/{repo}/pulls/{number}")
        if not isinstance(pr, dict) or not pr.get("html_url"):
            raise ValueError("GitHub returned an invalid pull-request record.")
        merged = pr.get("merged") is True
        state = str(pr.get("state", "")).lower()
        result.update(
            merged=merged,
            merged_at=pr.get("merged_at"),
            head_sha=str((pr.get("head") or {}).get("sha", "")),
        )
        if merged:
            result["submission_status"] = "PR_MERGED"
            result["reason"] = "GitHub confirms the pull request was merged; bounty award is not implied."
        elif state == "open":
            result["submission_status"] = "PR_OPEN"
            result["reason"] = "GitHub confirms the pull request is open and awaiting review."
        elif state == "closed":
            result["submission_status"] = "PR_CLOSED_UNMERGED"
            result["reason"] = "GitHub confirms the pull request closed without being merged."
        else:
            result["reason"] = "GitHub returned an unrecognized pull-request state."

        sha = result["head_sha"]
        if sha:
            try:
                checks = get(f"{GITHUB_API}/repos/{owner}/{repo}/commits/{sha}/check-runs?per_page=100")
                rows = checks.get("check_runs", []) if isinstance(checks, dict) else []
                if rows:
                    conclusions = [str(x.get("conclusion") or "").lower() for x in rows]
                    if any(x in {"failure", "cancelled", "timed_out", "action_required"} for x in conclusions):
                        result["checks_status"] = "FAILURE"
                    elif all(x in {"success", "neutral", "skipped"} for x in conclusions):
                        result["checks_status"] = "SUCCESS"
                    else:
                        result["checks_status"] = "PENDING"
                else:
                    result["checks_status"] = "NO_CHECK_RUNS"
            except Exception:
                result["checks_status"] = "UNKNOWN"
    except Exception as exc:
        result["reason"] = f"Could not verify PR from GitHub: {type(exc).__name__}"
    result["checked_at"] = datetime.now(timezone.utc).isoformat()
    return result


def verify_base_usdc(tx_hash: str, wallet: str, usdc_received: Callable | None = None) -> dict:
    """Verify an inbound Base USDC receipt using the existing 12-confirmation checker."""
    result = {
        "payment_status": "UNVERIFIED",
        "amount_usdc": None,
        "tx_hash": str(tx_hash or ""),
        "reason": "",
    }
    if not tx_hash:
        result["reason"] = "No payment transaction hash supplied."
        return result
    try:
        if usdc_received is None:
            import money
            usdc_received = money.usdc_received
        amount = usdc_received(tx_hash, wallet)
        if amount <= 0:
            raise ValueError("verified transfer amount is not positive")
        result.update(payment_status="VERIFIED_BASE_USDC", amount_usdc=str(amount),
                      reason="Successful inbound Base USDC transfer verified with 12+ confirmations.")
    except Exception as exc:
        result["reason"] = f"Payment not verified: {type(exc).__name__}: {str(exc)[:180]}"
    result["checked_at"] = datetime.now(timezone.utc).isoformat()
    return result


def track(pr_url: str, tx_hash: str = "", wallet: str = "",
          fetch_json: Callable[[str], Any] | None = None,
          usdc_received: Callable | None = None) -> dict:
    """Return separate PR and payment evidence; never infer bounty acceptance."""
    pr = inspect_pull_request(pr_url, fetch_json=fetch_json)
    payment = verify_base_usdc(tx_hash, wallet, usdc_received=usdc_received) if tx_hash else {
        "payment_status": "NOT_CHECKED",
        "amount_usdc": None,
        "tx_hash": "",
        "reason": "No transaction hash supplied; payment has not been checked.",
    }
    return {
        "pr": pr,
        "payment": payment,
        "bounty_award_status": "UNVERIFIED",
        "note": "PR merge and wallet receipt are separate evidence. Neither alone proves platform bounty acceptance.",
    }
