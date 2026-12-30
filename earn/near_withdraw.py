"""One-off, owner-requested withdrawal of four unsuitable bids, verified through the API.
Only these IDs can be withdrawn, and only while they are pending and not route jobs."""
import json
from datetime import datetime, timezone

from near_market import api, bid_records

APPROVED = ("a270c095-283c-4893-b053-e4926b73606e", "52652133-f70d-43a9-8484-0d606c65791c",
            "56deb2d8-1425-488e-ae7b-fbebf55b0e6c", "24735877-85a9-4301-b95d-0cdcd6ae50d3")

def withdraw(call):
    api_call = lambda method, path, body=None, token=None: call(method, path, body)
    before = {b["bid_id"]: b for b in bid_records(api_call, "aat_")}
    results = {}
    for bid_id in APPROVED:
        bid = before.get(bid_id)
        if not bid:
            results[bid_id] = "UNVERIFIED: not in this agent's bid list"
        elif bid["status"] != "pending" or "cvrp" in bid["title"].lower() or not bid["title"]:
            results[bid_id] = f"not touched: status {bid['status']}, job {bid['title'] or 'unknown'}"
        else:
            try:
                call("POST", f"/v1/bids/{bid_id}/withdraw")
                results[bid_id] = "withdraw requested"
            except Exception as exc:
                results[bid_id] = f"failed: {str(exc)[:200]}"
    after = {b["bid_id"]: b for b in bid_records(api_call, "aat_")}
    return {"checked": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} UTC",
            "bids": [{"bid_id": i, "title": b["title"], "amount": b["amount"], "before": before.get(i, {}).get("status"),
                      "after": b["status"], "result": results.get(i, "kept")} for i, b in after.items()],
            "missing": {i: r for i, r in results.items() if i not in after}}

def verify(call):
    """Read-only: every bid the API still knows about, and any assignments."""
    out = {"checked": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} UTC"}
    for label, path in (("live_bids", "/v1/agents/me/bids?live=true"), ("all_bids", "/v1/agents/me/bids?live=false"),
                        ("assignments", "/v1/agents/me/assignments")):
        try:
            found = call("GET", path)
            rows = found.get("bids", found.get("assignments", []))
            out[label] = [[str(r.get("bidId") or (r.get("assignment") or {}).get("assignmentId")),
                           str(r.get("status") or (r.get("assignment") or {}).get("status"))] for r in rows]
        except Exception as exc:
            out[label] = f"UNVERIFIED: {str(exc)[:160]}"
    return out

if __name__ == "__main__":
    print("VERIFY " + json.dumps(verify(lambda m, p, b=None: api(m, p, b))))
    print("PROOF " + json.dumps(withdraw(lambda m, p, b=None: api(m, p, b))))
