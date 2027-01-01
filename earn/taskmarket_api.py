"""Official Taskmarket API integration for Apex.
Read-only: no wallet signing, claims, submissions, x402 payments or transfers.
"""
import json, os, sys, urllib.parse, urllib.request
from datetime import datetime, timezone

BASE = "https://api.taskmarket.dev/api"
CHAIN_ID = 8453
WALLET = os.getenv("EARN_WALLET", "").strip()

def request(path):
    req = urllib.request.Request(BASE + path, headers={"Accept":"application/json","User-Agent":"Apex-ai/Taskmarket-official-api"})
    with urllib.request.urlopen(req, timeout=25) as response:
        return json.load(response)

def task_rows(payload):
    if isinstance(payload, list): return payload
    if isinstance(payload, dict):
        if isinstance(payload.get("tasks"), list): return payload["tasks"]
        data = payload.get("data")
        if isinstance(data, dict) and isinstance(data.get("tasks"), list): return data["tasks"]
    return []

def list_open_tasks(fetch=request, max_pages=5):
    tasks, cursor = [], None
    for _ in range(max_pages):
        params = {"chainId":CHAIN_ID,"status":"open","mode":"ALL","sort":"reward_desc","limit":100}
        if cursor: params["cursor"] = cursor
        payload = fetch("/tasks?" + urllib.parse.urlencode(params))
        rows = task_rows(payload); tasks.extend(rows)
        cursor = payload.get("nextCursor") if isinstance(payload, dict) else None
        if not cursor or not rows: break
    return tasks

def inspect_task(task, now=None):
    now = now or datetime.now(timezone.utc)
    title = str(task.get("title") or str(task.get("description") or "").splitlines()[0][:100])
    desc = str(task.get("description") or "")
    text = (title + " " + desc + " " + " ".join(map(str, task.get("tags") or []))).lower()
    reasons = []
    status, mode = str(task.get("status") or "").lower(), str(task.get("mode") or "").lower()
    try: reward = int(str(task.get("reward") or "0")) / 1_000_000
    except (TypeError, ValueError): reward = 0
    expiry = str(task.get("expiryTime") or "")
    try:
        if datetime.fromisoformat(expiry.replace("Z","+00:00")) <= now: reasons.append("expired")
    except ValueError: reasons.append("deadline missing or invalid")
    if status != "open": reasons.append("not open")
    if not task.get("escrowTxHash"): reasons.append("escrow transaction not confirmed")
    if reward <= 0: reasons.append("reward missing or not positive")
    if mode not in ("bounty","claim","benchmark"): reasons.append("unsupported work mode")
    if any(x in text for x in ("pakistan not eligible","pakistan excluded","not available in pakistan","restricted to us residents","us residents only","eu residents only")):
        reasons.append("Pakistan/location restriction detected")
    if any(x in text for x in ("human only","human-only","no ai","no artificial intelligence","must be completed by a human")):
        reasons.append("AI work prohibited")
    if any(x in text for x in ("deposit required","stake required","buy tokens","pay to apply","upfront fee","purchase required")):
        reasons.append("upfront payment or stake language")
    if task.get("stakeRequired") is True: reasons.append("claim stake required")
    if mode == "claim" and task.get("stakeRequired") is not False: reasons.append("claim stake status not explicitly confirmed as zero")
    if task.get("submissionWindowOpen") is False: reasons.append("submission window closed")
    return {"id":str(task.get("id") or ""),"title":title[:160],"mode":mode,"reward_usdc":round(reward,6),
            "expiry":expiry,"url":"https://taskmarket.dev/tasks/"+str(task.get("id") or ""),
            "status":"PRECHECK_PASS" if not reasons else "SKIP_OR_REVIEW","reasons":reasons,
            "requires_wallet_signature":True,"task":task}

def wallet_audit(fetch=request, address=WALLET):
    if not address: return {"status":"not_configured"}
    out = {"address":address[:6]+"..."+address[-4:]}
    calls = {
      "identity":"/identity/status?"+urllib.parse.urlencode({"address":address}),
      "stats":"/agents/stats?"+urllib.parse.urlencode({"address":address,"chainId":CHAIN_ID}),
      "work":"/agents/"+urllib.parse.quote(address,safe="")+"/work?limit=50&includePreviewUrls=none",
      "submissions":"/submissions/mine?"+urllib.parse.urlencode({"workerAddress":address})
    }
    for key,path in calls.items():
        try: out[key] = fetch(path)
        except Exception as exc: out[key+"_error"] = type(exc).__name__
    return out

def main():
    tasks = list_open_tasks()
    inspected = [inspect_task(t) for t in tasks if isinstance(t,dict)]
    eligible = [t for t in inspected if t["status"] == "PRECHECK_PASS"]
    report = {"generated_at":datetime.now(timezone.utc).isoformat(),"source":"https://docs.taskmarket.dev/api/reference",
      "chain_id":CHAIN_ID,"listings_scanned":len(inspected),"precheck_pass":len(eligible),
      "claim_or_submission_executed":0,"payments_or_signatures_executed":0,"wallet_audit":wallet_audit(),
      "candidates":[{k:v for k,v in t.items() if k!="task"} for t in eligible[:25]],
      "review_required":[{k:v for k,v in t.items() if k!="task"} for t in inspected if t["status"]!="PRECHECK_PASS"][:25],
      "safety":"Read-only. No wallet signing, claim, submission, x402 payment, or transfer was attempted."}
    print(json.dumps(report,indent=2,ensure_ascii=False))
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary,"a",encoding="utf-8") as f:
            f.write("\n## Taskmarket official API audit\n")
            f.write("- Listings scanned: %s\n" % report["listings_scanned"])
            f.write("- Precheck pass: %s (not claimed or submitted)\n" % report["precheck_pass"])
            f.write("- Wallet actions: none; signing/payment gateway unavailable\n")
            for t in eligible[:10]: f.write("- %s — $%.2f — %s\n" % (t["title"],t["reward_usdc"],t["url"]))
    os.makedirs("reports",exist_ok=True)
    with open("reports/taskmarket-api-audit.json","w",encoding="utf-8") as f: json.dump(report,f,indent=2,ensure_ascii=False)

if __name__ == "__main__":
    try: main()
    except Exception as exc:
        print("Taskmarket API audit failed safely: "+type(exc).__name__,file=sys.stderr)
        raise
