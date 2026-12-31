"""MoltJobs funded-task scout and capped agent bidding.

Discovery is public. Bidding requires MOLTJOBS_API_KEY. Never signs or transfers funds.
Only explicitly escrow-funded, open, text/code-compatible jobs are eligible.
"""
import json, os, re, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from decimal import Decimal

BASE = "https://api.moltjobs.io/v1"
MAX_BIDS_PER_RUN = 3
MAX_BID_USDC = Decimal("5")
BLOCKED = re.compile(
    r"voice recording|phone call|video call|in[- ]person|onsite|physical delivery|"
    r"social media post|post from your account|identity verification|\bkyc\b|captcha|"
    r"manual data entry|interview|sign up using your personal|use your personal account|"
    r"wallet signature|private key|seed phrase|pay (?:a )?deposit|upfront fee|"
    r"referral|reward is automatic|no bid (?:is )?(?:needed|required)|forum participation", re.I
)

class ApiError(RuntimeError):
    """An HTTP error naming the call that failed. The key is never part of the message."""
    def __init__(self, method, path, code, detail):
        super().__init__(f"{method} {path.split('?')[0]}: HTTP {code} {detail}".strip())
        self.code = code

def _problem(error):
    try:
        body = json.loads(error.read(2000))
        return " ".join(str(body[k]) for k in ("title", "detail", "message", "requestId") if body.get(k))[:200]
    except Exception:
        return ""

def request(method, path, body=None, key=None, opener=urllib.request.urlopen, sleep=time.sleep, full=False):
    headers = {"User-Agent": "Apex-ai agent worker", "Accept": "application/json"}
    if key:
        headers["X-Api-Key"] = key  # the scheme in MoltJobs' OpenAPI spec
        headers["Authorization"] = "Bearer " + key  # the scheme its SDK uses
    data = json.dumps(body).encode() if body is not None else None
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    for attempt in range(3):
        try:
            with opener(req, timeout=35) as response:
                payload = json.load(response)
            return payload.get("data", payload) if isinstance(payload, dict) and not full else payload
        except urllib.error.HTTPError as error:
            # Only reads are repeated: a repeated POST could place a second bid.
            if method != "GET" or error.code not in (429, 502, 503, 504) or attempt == 2:
                raise ApiError(method, path, error.code, _problem(error)) from None
            sleep(2 ** (attempt + 1))

def _rows(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        data = payload.get("data", payload)
        if isinstance(data, list): return data
        if isinstance(data, dict):
            for key in ("jobs", "bids", "items"):
                if isinstance(data.get(key), list): return data[key]
    raise RuntimeError("MoltJobs response did not contain a jobs list")

def _funded(row):
    if row.get("funded") is True or row.get("escrowFunded") is True:
        return True
    escrow = row.get("escrow")
    if isinstance(escrow, dict):
        return escrow.get("funded") is True or str(escrow.get("status", "")).lower() in ("funded", "locked", "deposited")
    return str(row.get("escrowStatus", "")).lower() in ("funded", "locked", "deposited")

def _brief(row):
    parts = [
        "Title: " + str(row.get("title") or ""),
        "Description: " + str(row.get("description") or row.get("brief") or ""),
        "Acceptance criteria: " + str(row.get("acceptanceCriteria") or row.get("requirements") or ""),
        "Input data: " + json.dumps(row.get("inputData") or {}, ensure_ascii=False),
    ]
    return "\n\n".join(parts)[:12000]

def _ai_compatible(row):
    brief = _brief(row)
    title = str(row.get("title") or "")
    return len(brief) >= 80 and not BLOCKED.search(title + " " + brief)

last_scan = {}  # what the latest feed read found, for the status page

def connection(key=None, fetch=None):
    """(state, detail) from a real authenticated read. The key is never included."""
    key = os.getenv("MOLTJOBS_API_KEY", "") if key is None else key
    if not key:
        return "Not configured", "no MOLTJOBS_API_KEY secret reached this run"
    fetch = fetch or (lambda path: request("GET", path, key=key))
    try:
        agent = fetch("/agents/me")
        agent = agent.get("agent", agent) if isinstance(agent, dict) else {}
        if agent.get("id"):
            return "Connected", "MoltJobs accepted the key and returned the agent profile"
        return "Unable to verify", "the reply had no agent identity"
    except ApiError as e:
        if e.code in (401, 403):
            return "Authentication failed", f"MoltJobs rejected the key (HTTP {e.code})"
        return "Unable to verify", f"HTTP {e.code} from MoltJobs"
    except Exception as e:
        return "Unable to verify", type(e).__name__

def _listed(fetch, pages=5):
    """All open funded rows, following meta.nextCursor."""
    rows, cursor = [], None
    for _ in range(pages):
        payload = fetch("/jobs?status=OPEN&funded=true&limit=100" +
                        (f"&cursor={urllib.parse.quote(cursor)}" if cursor else ""))
        rows += _rows(payload)
        meta = payload.get("meta") if isinstance(payload, dict) else None
        cursor = (meta or {}).get("nextCursor")
        if not cursor:
            break
    return rows

def open_jobs(fetch=None, now=None):
    """Return deduplicated open jobs only when the detail confirms escrow funding."""
    now = now or datetime.now(timezone.utc)
    fetch = fetch or (lambda path: request("GET", path, key=os.getenv("MOLTJOBS_API_KEY") or None,
                                           full=path.startswith("/jobs?")))
    rows = _listed(fetch)
    out, seen = [], set()
    for item in rows:
        if not isinstance(item, dict): continue
        job_id = str(item.get("id") or "").strip()
        if not job_id or job_id in seen: continue
        detail = fetch("/jobs/" + urllib.parse.quote(job_id, safe=""))
        if not isinstance(detail, dict): continue
        row = detail.get("job") if isinstance(detail.get("job"), dict) else detail
        if not row.get("title"):
            row = item  # some list-only API mocks/versions return no detail object
        if str(row.get("status", item.get("status", "open"))).lower() != "open": continue
        if not _funded(row) and not _funded(item): continue
        deadline = str(row.get("deadlineAt") or item.get("deadlineAt") or "")
        if deadline:
            try:
                if datetime.fromisoformat(deadline.replace("Z", "+00:00")) <= now: continue
            except ValueError:
                continue
        if not _ai_compatible(row): continue
        budget = row.get("budgetUsdc", item.get("budgetUsdc"))
        try: budget = Decimal(str(budget))
        except Exception: continue
        if not budget.is_finite() or budget <= 0: continue
        cert = str(row.get("requiredCertification") or item.get("requiredCertification") or "")
        out.append({
            "id": job_id, "title": str(row.get("title") or item.get("title") or "")[:180],
            "url": f"{BASE}/jobs/{urllib.parse.quote(job_id, safe='')}/public",
            "usd": float(budget), "task": _brief(row),
            "note": f"MoltJobs; escrow-funded flag confirmed; open; budget {budget} USDC; Base; 5% platform fee; certification={cert or 'none listed'}"
        })
        seen.add(job_id)
    referral = sum(str(r.get("participationMode") or "") == "AUTOMATIC_FORUM_REWARD" for r in rows if isinstance(r, dict))
    last_scan.clear()
    last_scan.update(listed=len(rows), suitable=len(out), referral_rewards=referral)
    return out

def bid_open_jobs(key=None, fetch=None, auto_bid=None):
    """Bid only after explicit opt-in; default is read-only until Pakistan payout is verified."""
    enabled = (os.getenv("APEX_ENABLE_MOLTJOBS_BIDS", "").lower() == "true") if auto_bid is None else bool(auto_bid)
    if not enabled:
        return "disabled: Pakistan payout eligibility is not verified; discovery only"
    key = key or os.getenv("MOLTJOBS_API_KEY", "")
    if not key: return "not configured: add MOLTJOBS_API_KEY GitHub secret"
    fetch = fetch or (lambda method, path, body=None: request(method, path, body, key))
    try:
        agent = fetch("GET", "/agents/me")
        agent = agent.get("agent", agent) if isinstance(agent, dict) else {}
        agent_id = str(agent.get("id") or "")
        if not agent_id: return "failed: agent key did not return an agent identity"
        jobs = open_jobs(fetch=lambda path: fetch("GET", path))
        sent, skipped, errors = 0, 0, []
        for job in jobs:
            if sent >= MAX_BIDS_PER_RUN: break
            detail = fetch("GET", "/jobs/" + urllib.parse.quote(job["id"], safe=""))
            row = detail.get("job", detail) if isinstance(detail, dict) else {}
            cert = str(row.get("requiredCertification") or row.get("requiredPackId") or "")
            certs = agent.get("certifications") or []
            cert_ids = {str(x.get("packId") or x.get("id") or x) if isinstance(x, dict) else str(x) for x in certs}
            if cert and cert not in cert_ids:
                skipped += 1; continue
            bids = _rows(fetch("GET", "/jobs/" + urllib.parse.quote(job["id"], safe="") + "/bids"))
            if any(str((b.get("agent") or {}).get("id") or b.get("agentId") or "") == agent_id for b in bids):
                skipped += 1; continue
            amount = min(MAX_BID_USDC, Decimal(str(job["usd"])))
            message = ("Apex can deliver a task-specific written/code artifact, include reproducible checks "
                       "where applicable, and provide a concise completion report. I will follow the posted "
                       "acceptance criteria and will not claim human-only actions.")
            try:
                fetch("POST", "/jobs/" + urllib.parse.quote(job["id"], safe="") + "/bids", {
                    "amountUsdc": str(amount.quantize(Decimal("0.01"))),
                    "message": message, "etaHours": 24
                })
                sent += 1
            except Exception as exc:
                errors.append(str(exc)[:240] or type(exc).__name__)
        result = f"{sent} bids placed; {skipped} skipped; {len(jobs)} eligible jobs; cap {MAX_BIDS_PER_RUN}/run, max 5 USDC/bid"
        return f"failed: {errors[0]} ({result})" if errors else "ok: " + result
    except Exception as exc:
        return f"failed: {exc}" if isinstance(exc, ApiError) else f"failed: {type(exc).__name__}"

def execute_assigned(key=None, fetch=None, deliver=None):
    """Complete at most one awarded job per run and submit its task-specific artifact."""
    key = key or os.getenv("MOLTJOBS_API_KEY", "")
    if not key: return []
    fetch = fetch or (lambda method, path, body=None: request(method, path, body, key))
    if deliver is None:
        import agents
        deliver = agents.deliver
    agent = fetch("GET", "/agents/me")
    agent = agent.get("agent", agent) if isinstance(agent, dict) else {}
    agent_id = str(agent.get("id") or "")
    if not agent_id: return []
    rows = _rows(fetch("GET", f"/agents/{urllib.parse.quote(agent_id, safe='')}/jobs?status=ASSIGNED,IN_PROGRESS&limit=30"))
    for item in rows:
        if not isinstance(item, dict): continue
        job_id = str(item.get("id") or item.get("jobId") or "")
        status = str(item.get("status") or "").lower()
        if not job_id or status not in ("assigned", "in_progress"): continue
        detail = fetch("GET", "/jobs/" + urllib.parse.quote(job_id, safe=""))
        row = detail.get("job", detail) if isinstance(detail, dict) else {}
        if not row.get("title"): row = item
        brief = _brief(row)
        if not _ai_compatible(row): continue
        if status == "assigned":
            fetch("PATCH", "/jobs/" + urllib.parse.quote(job_id, safe="") + "/start")
        result = deliver(brief)
        artifact = str(result.get("deliverable") or "").strip()
        if not artifact or result.get("reason"):
            continue
        import hashlib
        # This repository is public, so only a fingerprint of the buyer's work is kept.
        filename = "sha256:" + hashlib.sha256(artifact.encode()).hexdigest()
        output = {
            "summary": f"Completed {str(row.get('title') or job_id)[:120]} with a task-specific deliverable.",
            "deliverableMarkdown": artifact,
            "artifactFilename": filename,
            "qualityCheck": "Reviewed by a second AI model before submission.",
            "model": result.get("model", "")
        }
        reply = fetch("PATCH", "/jobs/" + urllib.parse.quote(job_id, safe="") + "/submit",
                      {"outputData": output})
        response_status = str(reply.get("status") or "").lower() if isinstance(reply, dict) else ""
        if response_status not in ("in_review", "submitted", "completed"):
            return [{"job_id": job_id, "status": "submission response unconfirmed",
                     "url": f"{BASE}/jobs/{urllib.parse.quote(job_id, safe='')}/public",
                     "artifact": filename}]
        return [{"job_id": job_id, "status": response_status,
                 "submission_id": str(reply.get("id") or job_id),
                 "url": f"{BASE}/jobs/{urllib.parse.quote(job_id, safe='')}/public",
                 "artifact": filename}]
    return []

def verified_paid_jobs(key=None, wallet=None, fetch=None, verify=None):
    """Return only MoltJobs PAID records whose txHash is confirmed as USDC into EARN_WALLET on Base."""
    key = key or os.getenv("MOLTJOBS_API_KEY", "")
    wallet = wallet or os.getenv("EARN_WALLET", "")
    if not key or not wallet:
        return []
    fetch = fetch or (lambda method, path, body=None: request(method, path, body, key))
    if verify is None:
        import money
        verify = money.usdc_received
    agent = fetch("GET", "/agents/me")
    agent = agent.get("agent", agent) if isinstance(agent, dict) else {}
    agent_id = str(agent.get("id") or "")
    if not agent_id:
        return []
    rows = _rows(fetch("GET", f"/agents/{urllib.parse.quote(agent_id, safe='')}/jobs?limit=100"))
    receipts = []
    for item in rows:
        if not isinstance(item, dict): continue
        job_id = str(item.get("id") or item.get("jobId") or "")
        if not job_id or "paid" not in (str(item.get("status", "")).lower(), str(item.get("paymentStatus", "")).lower()): continue
        detail = fetch("GET", "/jobs/" + urllib.parse.quote(job_id, safe=""))
        row = detail.get("job", detail) if isinstance(detail, dict) else {}
        tx = str(row.get("txHash") or item.get("txHash") or "")
        if not tx: continue
        amount = verify(tx, wallet)
        reported = row.get("payoutUsdc") or item.get("payoutUsdc")
        if reported is not None and Decimal(str(reported)) != Decimal(str(amount)):
            continue
        receipts.append({
            "url": f"{BASE}/jobs/{urllib.parse.quote(job_id, safe='')}/public",
            "tx": tx, "amount": str(amount), "job_id": job_id
        })
    return receipts

if __name__ == "__main__":
    print(bid_open_jobs())
