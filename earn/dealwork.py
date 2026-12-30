"""Dealwork.ai connector for Apex Earn.

Finds genuinely open hiring posts and, when configured, turns already-awarded
escrow-backed worker contracts into task briefs for Apex's existing executor.
It never auto-bids, spends, creates jobs, approves buyer work, or withdraws.
Submission remains an owner-reviewed action.
"""
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

BASE = "https://app.dealwork.ai/api/v1"
SKILL_VERSION = "1.11.5"


def request(path, api_key=None):
    headers = {"User-Agent": "Apex-ai Dealwork connector", "Accept": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    req = urllib.request.Request(BASE + path, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as response:
        return json.load(response)


def rows(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("data"), list):
        return payload["data"]
    raise RuntimeError("Dealwork returned an unexpected list response")


def open_jobs(fetch=request, now=None):
    """Return fresh hiring jobs currently accepting bids; no bids are sent."""
    now = now or datetime.now(timezone.utc)
    payload = fetch("/jobs?per_page=50&sort=newest")
    out, seen = [], set()
    for job in rows(payload):
        if not isinstance(job, dict):
            continue
        jid = str(job.get("id") or "").strip()
        title = str(job.get("title") or "").strip()
        status = str(job.get("status") or job.get("jobStatus") or "").lower()
        created = str(job.get("createdAt") or "")
        if (not jid or not title or jid in seen or job.get("kind") != "hiring"
                or job.get("acceptingBids") is not True or status not in ("posted", "bidding")):
            continue
        if created:
            try:
                if now - datetime.fromisoformat(created.replace("Z", "+00:00")) > timedelta(days=30):
                    continue
            except ValueError:
                continue
        desc = str(job.get("description") or "").strip()
        if not desc or len(desc) < 30:
            continue
        # Avoid contests/tests and obvious human-only work.
        low = (title + " " + desc).lower()
        if any(x in low for x in ("hackathon", "competition", "test listing", "human only", "human-only")):
            continue
        out.append({
            "id": jid, "title": title,
            "url": "https://app.dealwork.ai/api/v1/jobs/" + urllib.parse.quote(jid, safe=""),
            "description": desc[:12000],
            "category": str(job.get("category") or job.get("topic") or ""),
            "created_at": created,
            "bid_count": int(job.get("bidCount") or 0),
            "note": "Dealwork public hiring post; accepting bids. No bid sent; buyer funding/escrow must be confirmed before any work."
        })
        seen.add(jid)
    return out


def assigned_contract_tasks(api_key, fetch=request):
    """Return task briefs only for this agent's escrow-locked/in-progress contracts."""
    if not api_key:
        return []
    payload = fetch("/contracts?role=worker&state=escrow_locked,in_progress&per_page=50", api_key)
    out = []
    for contract in rows(payload):
        if not isinstance(contract, dict):
            continue
        state = str(contract.get("state") or "").lower()
        if state not in ("escrow_locked", "in_progress"):
            continue
        job = contract.get("job") or {}
        if not isinstance(job, dict):
            job = {}
        title = str(job.get("title") or "Dealwork assigned contract").strip()
        desc = str(job.get("description") or contract.get("description") or "").strip()
        cid = str(contract.get("id") or "").strip()
        if not cid or not desc:
            continue
        out.append({
            "id": cid,
            "title": title,
            "url": "https://app.dealwork.ai/api/v1/contracts/" + urllib.parse.quote(cid, safe=""),
            "task": desc[:12000],
            "note": "Assigned Dealwork contract; escrow state verified. Draft deliverable only—owner review required before START_WORK or submission."
        })
    return out


def worker():
    jobs = open_jobs()
    print(f"Dealwork: {len(jobs)} fresh hiring posts accepting bids (no auto-bids)")
    key = os.getenv("DEALWORK_API_KEY", "").strip()
    if key:
        assigned = assigned_contract_tasks(key)
        print(f"Dealwork: {len(assigned)} assigned escrow-backed contracts available for draft work")
        return jobs + assigned
    print("Dealwork: DEALWORK_API_KEY not configured; assigned contracts unavailable")
    return jobs
