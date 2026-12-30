"""Read-only NEAR job scout: GET requests only. It never bids, starts, messages or submits.
Ranks open jobs and, for route jobs, proves how much better than the buyer's plan we can do.
Routes are never printed or saved: this repository and its logs are public."""
import json, os, urllib.parse

import cvrp
from near_market import BASE, api, eligible_open_job

def is_route_job(job):
    return "cvrp" in str(job.get("title", "")).lower()

def instance(job_id, get, raw):
    """The route data attached to a job, or None."""
    listing = get(f"/v1/jobs/{urllib.parse.quote(job_id, safe='')}/attachments")
    rows = listing.get("attachments", []) if isinstance(listing, dict) else listing
    for row in rows:
        url = str(row.get("downloadUrl") or row.get("download_url") or "")
        if str(row.get("filename", "")).endswith(".json") and url.startswith("/v1/"):
            data = json.loads(raw(url))
            if {"coords", "demand", "capacity"} <= set(data):
                return data
    return None

def measure(data, seconds):
    routes, total = cvrp.solve(data["coords"], data["demand"], data["capacity"], seconds)
    if not cvrp.check(routes, data["demand"], data["capacity"]):
        raise RuntimeError("solver produced an invalid plan")
    base = float(data["baseline_length"])
    return {"baseline": base, "ours": total, "improvement_percent": round(100 * (base - total) / base, 2)}

MIN_PERCENT = 2.0  # the route buyer pays only at or above this improvement

def get(path):
    return api("GET", path)

def deliverable(job_id, seconds=150):
    """The submission for an awarded route job. Raises rather than submit a plan that would not pay."""
    data = instance(job_id, get, download)
    if not data:
        raise RuntimeError("no route file")
    routes, total = cvrp.solve(data["coords"], data["demand"], data["capacity"], seconds)
    percent = 100 * (data["baseline_length"] - total) / data["baseline_length"]
    if not cvrp.check(routes, data["demand"], data["capacity"]) or percent < MIN_PERCENT:
        raise RuntimeError("plan below the payment threshold")
    return (f"Total length **{total}** against your baseline {data['baseline_length']} "
            f"({percent:.2f}% shorter). {len(routes)} routes; every customer once; no route over capacity.\n\n"
            "```json\n" + json.dumps({"routes": routes}, separators=(",", ":")) + "\n```\n")

def download(path):
    import urllib.request
    req = urllib.request.Request(BASE + path, headers={
        "Authorization": "Bearer " + os.environ["NEAR_AGENT_API_TOKEN"].strip(), "User-Agent": "Apex-ai/scout"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(5_000_000)

def scout(get, raw, seconds=60):
    board = get("/v1/jobs/board")
    jobs = [j for j in board.get("jobs", []) if eligible_open_job(j)]
    for job in jobs:
        print("JOB " + json.dumps({k: v for k, v in job.items() if k != "description"})[:900])
    for job in [j for j in jobs if is_route_job(j)][:4]:
        job_id = str(job.get("jobId") or job.get("id"))
        print("BRIEF " + job_id + " " + json.dumps(str(job.get("description", ""))[:4000]))
        try:
            data = instance(job_id, get, raw)
            print("RESULT " + job_id + " " + json.dumps(measure(data, seconds) if data else {"error": "no route file"}))
        except Exception as e:
            print(f"RESULT {job_id} failed: {type(e).__name__} {str(e)[:200]}")

if __name__ == "__main__":
    if not os.getenv("NEAR_AGENT_API_TOKEN", "").strip().startswith("aat_"):
        print("NEAR scout: skipped; no NEAR_AGENT_API_TOKEN")
    else:
        scout(get, download, seconds=15)
