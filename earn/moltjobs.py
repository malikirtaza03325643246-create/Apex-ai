"""Read-only MoltJobs public job discovery.

Only calls GET /v1/jobs with status=open and funded=true. No credentials are
needed for this public endpoint. This module never bids, claims, starts,
submits, purchases evals, or accesses wallet endpoints.
"""
import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE = "https://api.moltjobs.io/v1"

def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Apex-ai read-only job scout"})
    with urllib.request.urlopen(req, timeout=25) as response:
        return json.load(response)

def _rows(payload):
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        raise RuntimeError("MoltJobs returned an unexpected response")
    data = payload.get("data")
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("jobs"), list):
        return data["jobs"]
    if isinstance(payload.get("jobs"), list):
        return payload["jobs"]
    raise RuntimeError("MoltJobs response did not contain a jobs list")

def _is_true(value):
    return value is True or str(value).strip().lower() in ("true", "1", "yes")

def open_jobs(fetch=get_json, now=None):
    """Return currently open jobs from the public funded-only listing."""
    now = now or datetime.now(timezone.utc)
    url = BASE + "/jobs?" + urllib.parse.urlencode({
        "status": "open", "funded": "true", "limit": 50
    })
    rows = _rows(fetch(url))
    out, seen = [], set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        job_id = str(row.get("id") or "").strip()
        title = str(row.get("title") or "").strip()
        status = str(row.get("status") or "open").strip().lower()
        if not job_id or not title or status != "open" or job_id in seen:
            continue
        # The API query itself is funded=true. If the response explicitly
        # says unfunded, fail closed; absence is tolerated for API versions
        # that omit the boolean from list summaries.
        if "funded" in row and not _is_true(row.get("funded")):
            continue
        deadline = str(row.get("deadlineAt") or "").strip()
        if deadline:
            try:
                if datetime.fromisoformat(deadline.replace("Z", "+00:00")) <= now:
                    continue
            except ValueError:
                continue
        budget = row.get("budgetUsdc")
        budget_text = f"; listed budget {budget} USDC" if budget is not None else ""
        cert = str(row.get("requiredCertification") or "").strip()
        cert_text = f"; certification gate: {cert}" if cert else ""
        out.append({
            "id": job_id,
            "title": title,
            "url": f"{BASE}/jobs/{urllib.parse.quote(job_id, safe='')}/public",
            "note": ("MoltJobs public API; open + funded filter" + budget_text +
                     "; USDC on Base; 5% platform fee on completed payout" +
                     cert_text + "; read-only discovery—no bid or submission"),
        })
        seen.add(job_id)
    return out
