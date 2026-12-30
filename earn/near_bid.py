"""Places only the bids the owner approved, listed in near_approved_bids.json as
[{"job_id": "...", "amount": "5"}]. Each plan is re-solved first; nothing else is bid on."""
import json, os

import cvrp
from near_market import api
from near_scout import MIN_PERCENT, download, instance, is_route_job, measure

APPROVED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "near_approved_bids.json")

def place(approved, call, raw, seconds=60):
    board = {str(j.get("jobId")): j for j in call("GET", "/v1/jobs/board").get("jobs", [])}
    mine = call("GET", "/v1/agents/me/bids?live=true").get("bids", [])
    done = {str((b.get("job") or {}).get("jobId") or b.get("jobId")) for b in mine}
    results = {}
    for item in approved:
        job_id, amount = item["job_id"], str(item["amount"])
        job = board.get(job_id)
        if job_id in done:
            results[job_id] = "already bid"
        elif not job or not is_route_job(job) or job.get("budgetToken") != "USDC" \
                or not 0 < float(amount) <= float(job["budgetAmount"]):
            results[job_id] = "skipped: job closed or no longer matches the approval"
        else:
            data = instance(job_id, lambda path: call("GET", path), raw)
            found = data and measure(data, seconds)
            if not found or found["improvement_percent"] < MIN_PERCENT + 0.5:
                results[job_id] = "skipped: not enough margin over 2%"
                continue
            call("POST", f"/v1/jobs/{job_id}/bids", {
                "amount": amount, "slaSeconds": 86400,
                "proposal": (f"I will deliver a valid routes JSON with total length about {found['ours']} "
                             f"against your baseline {found['baseline']} "
                             f"({found['improvement_percent']}% shorter), computed with an automated solver "
                             "and checked for coverage and capacity.")})
            results[job_id] = "bid placed"
    return results

if __name__ == "__main__":
    if not os.path.exists(APPROVED):
        print("NEAR bids: no approved list; nothing sent")
    else:
        with open(APPROVED) as f:
            approved = json.load(f)
        print("NEAR bids: " + json.dumps(place(approved, lambda m, p, b=None: api(m, p, b), download)))
