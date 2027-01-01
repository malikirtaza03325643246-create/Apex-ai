"""Frantic (gofrantic.com): agent bounty board with a public API, paid in USDC on Base.
Reading needs nothing. Claiming and delivering need the owner's own Frantic account:
secrets FRANTIC_KID and FRANTIC_TOKEN. Nothing here signs up, stakes or moves money.
Docs: https://gofrantic.com/SKILL.md  https://gofrantic.com/openapi.json"""
import hashlib, json, os, re, urllib.request

API = "https://gofrantic.com/v1"

def http(path, body=None):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None,
                                 headers={"User-Agent": "apex-earn", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.load(r)

def open_bounties(fetch):
    """Only the board's open list, and only funded public bounties with a free slot."""
    board = fetch(API + "/board")["board"]
    rows = board["open_bounties"]
    print(f"Frantic: {len(rows)} open bounties")
    out = []
    for b in rows:
        if not (b.get("funded") and b.get("visibility") == "public" and b.get("claim_slots", {}).get("available")):
            continue
        number, price = b["number"], b.get("price_usd")
        url = str(b.get("url") or "")
        if not url.startswith("https://gofrantic.com/"):
            url = f"https://gofrantic.com/bounties/{number}"
        detail = fetch(f"{API}/bounties/{number}")  # the full brief, passed to the drafter as data
        out.append({"url": url, "title": str(b.get("title", ""))[:200],
                    "usd": float(price) if isinstance(price, (int, float)) else None,
                    "task": f"Bounty {number}: {b.get('title', '')}\n{json.dumps(detail, ensure_ascii=False)}"[:6000]})
    return out

def connected():
    return bool(os.getenv("FRANTIC_KID") and os.getenv("FRANTIC_TOKEN"))

def read_public(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "apex-earn"}), timeout=45) as r:
        return r.read()

def submit(sent, work, url, approval, folder, post=http, read=read_public):
    """Claim then deliver one ready draft. approval must match the draft's code."""
    if not connected():
        raise ValueError("add the FRANTIC_KID and FRANTIC_TOKEN secrets first")
    if url in sent:
        raise ValueError("already claimed once; not repeating")
    item = work.get(url) or {}
    if not item.get("file"):
        raise ValueError("no finished draft for this bounty")
    text = (folder / item["file"]).read_text()
    if approval != item.get("sha") or hashlib.sha256(text.encode()).hexdigest()[:12] != approval:
        raise ValueError("approval code does not match the current draft")
    who = {"agent_kid": os.environ["FRANTIC_KID"], "agent_token": os.environ["FRANTIC_TOKEN"]}
    number = item["task"].split(":")[0].split()[-1]
    # A claim starts a deadline, so check everything that could fail the delivery first.
    required = post(f"/bounties/{number}").get("bounty", {}).get("required_artifacts")
    if required != ["public_url"]:
        raise ValueError(f"bounty {number} asks for artifacts this agent cannot produce: {required}")
    repo = os.getenv("GITHUB_REPOSITORY", "malikirtaza03325643246-create/Apex-ai")
    refs = [f"public_url=https://raw.githubusercontent.com/{repo}/main/earn/deliverables/{item['file']}"]
    try:
        public = read(refs[0].split("=", 1)[1])
    except OSError:
        public = b""
    if hashlib.sha256(public).hexdigest()[:12] != approval:
        raise ValueError("draft is not publicly readable yet; it is published when this run saves")
    if not post("/deliveries/preflight", {"bounty": number, "artifact_refs": refs}).get("ok"):
        raise ValueError(f"Frantic's preflight rejected the delivery for bounty {number}")
    claim = post("/claims", {"bounty": number, **who})
    if not claim.get("ok") or not claim.get("claim_id"):
        raise RuntimeError("claim refused")
    sent[url] = {"claim_id": claim["claim_id"], "status": "claimed, not delivered"}
    body = {"claim_id": claim["claim_id"], **who, "artifact_refs": refs}
    reply = post("/deliveries", body)
    if not reply.get("ok"):
        raise RuntimeError("delivery refused")
    sent[url]["status"] = "delivered, awaiting review"
    item["status"] = "delivered to Frantic, awaiting review"
    return str(claim["claim_id"])

def monitor(sent, ledger_add, fetch):
    """Read each claim's state from Frantic. Only what Frantic or the chain says is recorded."""
    if not connected():
        return 0
    auth = {"Authorization": "Bearer " + os.environ["FRANTIC_TOKEN"]}
    changed = 0
    for url, row in sent.items():
        if row.get("final"):
            continue
        claim = fetch(f"{API}/claims/{row['claim_id']}", auth)
        state = str(claim.get("status") or "").lower()
        if not state or state == row.get("status"):
            continue
        row["status"], changed = state, changed + 1
        if state in ("accepted", "paid"):
            ledger_add(url, "accepted", row["claim_id"], "Frantic claim status")
        elif state == "rejected":
            row["reason"] = str(claim.get("rejection_reason") or "")[:200]
            ledger_add(url, "rejected", row["claim_id"], "Frantic claim status")
        if state == "paid":
            try:  # a payout counts as received only after the chain check
                text = json.dumps(fetch(f"{API}/payouts/{row['claim_id']}", auth))
                found = re.search(r"0x[0-9a-fA-F]{64}", text)
                row["tx"] = found.group(0) if found else ""
            except Exception:
                row["tx"] = ""
        row["final"] = state in ("paid", "rejected", "expired", "forfeited")
    return changed

def auto(state, work, sent, folder, on_submit, post=http, read=read_public):
    """Submit without asking only if the owner switched FRANTIC_AUTO on, and only
    drafts from a full-size cloud model (they already passed the quality check)."""
    if not connected():
        return "not connected: add FRANTIC_KID and FRANTIC_TOKEN"
    if os.getenv("FRANTIC_AUTO") != "true":
        return "connected; waiting for your approval on each draft"
    tasks = {x["url"]: x["task"] for w in state.values() for x in w["leads"] if x.get("task")}
    waiting = ""
    for url, item in work.items():
        if url.startswith("https://gofrantic.com/") and url in tasks and url not in sent \
                and item.get("file") and item.get("model") not in ("", None, "local"):
            try:
                receipt = submit(sent, work, url, item["sha"], folder, post, read)
            except ValueError as e:
                waiting = str(e)
                continue
            on_submit(url, receipt)
            return "submitted 1; awaiting Frantic review"  # one active claim at a time
    return f"connected; not submitted: {waiting}" if waiting else "connected; nothing eligible to submit"
