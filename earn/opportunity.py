"""One record shape for every source, with three-state eligibility. UNKNOWN never counts as YES."""
import gates

YES, NO, UNKNOWN = "YES", "NO", "UNKNOWN"

# Facts that the platform itself documents. Anything not listed stays UNKNOWN.
PLATFORM_FACTS = {
    "near": {"pakistan": NO, "ai_allowed": YES, "payout": "NEAR network, not Base USDC",
             "submission": "disabled under Base-USDC-only policy", "funding_evidence": "payment is held at award, not before"},
    "MoltJobs funded jobs": {"funded": YES, "ai_allowed": YES, "payout": "USDC on Base",
                             "submission": "MoltJobs API", "funding_evidence": "listing is marked escrow-funded"},
}

def build(source, item, task_id=""):
    """item: a lead or bid with title, url and optional task text, usd and deadline."""
    facts = PLATFORM_FACTS.get(source, {})
    text = " ".join(str(item.get(k) or "") for k in ("title", "task", "description"))
    blocker = gates.blocked(text)
    row = {"source": source, "task_id": str(task_id or item.get("moltjobs_id") or item.get("taskmarket_id") or ""), "url": item.get("url", ""),
           "title": str(item.get("title") or "")[:160], "reward_usd": item.get("usd"),
           "deadline": item.get("deadline") or "",
           "funded": YES if item.get("funded_verified") else facts.get("funded", UNKNOWN),
           "pakistan": YES if item.get("pakistan_eligible") else facts.get("pakistan", UNKNOWN),
           "ai_allowed": YES if item.get("ai_allowed") else facts.get("ai_allowed", UNKNOWN),
           "human_action": YES if blocker else (NO if item.get("task") else UNKNOWN), "blocker": blocker or "",
           "payout": facts.get("payout", ""), "submission": facts.get("submission", ""),
           "funding_evidence": facts.get("funding_evidence", "")}
    row["eligible"] = verdict(row)
    return row

def verdict(row):
    if row["human_action"] == YES or NO in (row["funded"], row["pakistan"], row["ai_allowed"]):
        return NO
    if row["human_action"] == NO and {row["funded"], row["pakistan"], row["ai_allowed"]} == {YES}:
        return YES
    return UNKNOWN

def collect(state, canonical):
    """One record per canonical URL across all sources."""
    out = {}
    for source, worker in state.items():
        for item in worker["leads"]:
            out.setdefault(canonical(item["url"]), build(source, item))
    return list(out.values())

def summary(rows):
    return {v: sum(r["eligible"] == v for r in rows) for v in (YES, NO, UNKNOWN)}
