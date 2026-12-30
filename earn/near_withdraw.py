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

if __name__ == "__main__":
    print("PROOF " + json.dumps(withdraw(lambda m, p, b=None: api(m, p, b))))
