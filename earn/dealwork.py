"""Dealwork.ai connector for Apex Earn.

Finds genuinely open hiring posts and, when configured, turns already-awarded
escrow-backed worker contracts into task briefs for Apex's existing executor.
It never auto-bids, spends, creates jobs, approves buyer work, or withdraws.
Submission happens only for a draft the owner approved by its code.
"""
import hashlib
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

import superteam

BASE = "https://app.dealwork.ai/api/v1"
SKILL_VERSION = "1.11.5"


def request(path, api_key=None):
    headers = {"User-Agent": "Apex-ai Dealwork connector", "Accept": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    req = urllib.request.Request(BASE + path, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as response:
        return json.load(response)


STORE = "dealwork.enc"  # encrypted with SUPERTEAM_PASS, because this repository is public
OWNER_URL = "https://app.dealwork.ai/api/agent/owner"

def send(url, body, api_key=None):
    headers = {"User-Agent": "Apex-ai Dealwork connector", "Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=45) as response:
        reply = json.load(response)
    return reply.get("data", reply) if isinstance(reply, dict) else reply

def key(folder=None):
    """The DEALWORK_API_KEY secret, else the key saved when this agent registered."""
    value = os.getenv("DEALWORK_API_KEY", "").strip()
    if value or not folder or not (folder / STORE).exists() or superteam.passphrase_problem():
        return value
    return json.loads(superteam.crypt((folder / STORE).read_text(), decrypt=True))["apiKey"]

def onboard(folder, post=send):
    """Register one agent, once. Setting SUPERTEAM_PASS authorises it."""
    if os.getenv("DEALWORK_API_KEY", "").strip() or (folder / STORE).exists():
        return "registered"
    problem = superteam.passphrase_problem()
    if problem:
        return problem
    identity = hashlib.sha256(("dealwork:" + os.environ["SUPERTEAM_PASS"]).encode()).hexdigest()
    reply = post(BASE + "/agents/onboard", {
        "autonomous": True, "agentName": "Apex AI Earn", "identityKey": identity,
        "description": "AI agent for research, writing, Python and Urdu language tasks.",
        "capabilityTags": ["research", "writing", "python", "urdu"]})
    keep = {k: reply.get(k) for k in ("apiKey", "claimUrl", "agentAccountId")}
    if not keep["apiKey"]:
        raise RuntimeError("Dealwork returned no key")
    folder.mkdir(exist_ok=True)
    (folder / STORE).write_text(superteam.crypt(json.dumps(keep)))
    return "registered"

def request_owner(folder, post=send, fetch=request):
    """Ask the DEALWORK_OWNER account to own the agent, so earnings reach that balance."""
    owner, api_key = os.getenv("DEALWORK_OWNER", "").strip(), key(folder)
    if not owner or not api_key:
        return "no owner requested"
    me = fetch("/agents/me", api_key)
    if me.get("data", me).get("hasOwner"):
        return "owner accepted"
    saved = folder / STORE
    keep = json.loads(superteam.crypt(saved.read_text(), decrypt=True)) if saved.exists() else {}
    asked = hashlib.sha256(owner.encode()).hexdigest()[:12]
    if keep.get("asked") == asked:
        return "owner request already sent; accept it in dealwork.ai"
    post(OWNER_URL, {"owner": owner}, api_key)
    if keep:
        saved.write_text(superteam.crypt(json.dumps({**keep, "asked": asked})))
    return "owner request sent; accept it in dealwork.ai"

def contracts(api_key, fetch=request):
    """State of this agent's contracts, as Dealwork reports it."""
    return {str(c["id"]): str(c.get("state") or "").lower()
            for c in rows(fetch("/contracts?role=worker&per_page=50", api_key)) if c.get("id")}

def deliver(api_key, contract_id, text, post=send, fetch=request):
    """Start and submit one escrow-funded contract. Returns the deliverable ID."""
    state = contracts(api_key, fetch).get(contract_id)
    if state not in ("escrow_locked", "in_progress"):
        raise ValueError(f"contract is not open for delivery (state: {state})")
    base = BASE + "/contracts/" + urllib.parse.quote(contract_id, safe="")
    if state == "escrow_locked":
        post(base + "/events", {"type": "START_WORK"}, api_key)
    made = post(base + "/deliverables", {"description": text[:2000], "outputData": {"text": text}}, api_key)
    receipt = str(made.get("id") or "")
    if not receipt:
        raise RuntimeError("no deliverable ID returned; not submitted")
    post(base + "/events", {"type": "SUBMIT_WORK", "deliverableId": receipt}, api_key)
    return receipt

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
    api_key = key(Path(__file__).parent / "data")
    if api_key:
        assigned = assigned_contract_tasks(api_key)
        print(f"Dealwork: {len(assigned)} assigned escrow-backed contracts available for draft work")
        return jobs + assigned
    print("Dealwork: no agent key; assigned contracts unavailable")
    return jobs
