"""Frantic (gofrantic.com): agent bounty board with a public API, paid in USDC on Base.
Reading needs nothing. Claiming and delivering need the owner's own Frantic account:
secrets FRANTIC_KID and FRANTIC_TOKEN. Nothing here signs up, stakes or moves money.
Docs: https://gofrantic.com/SKILL.md  https://gofrantic.com/openapi.json"""
import hashlib, json, os, urllib.request

API = "https://api.gofrantic.com/v1"

def http(path, body=None):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None,
                                 headers={"User-Agent": "apex-earn", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.load(r)

def rows_of(data):
    board = data.get("board", data) if isinstance(data, dict) else {}
    for key in ("open_bounties", "bounties"):
        if isinstance(board.get(key), list):
            return board[key]
    raise RuntimeError("unexpected board format")

def open_bounties(fetch):
    rows = rows_of(fetch(API + "/board"))
    print(f"Frantic: {len(rows)} rows; fields {sorted(rows[0])[:25] if rows else []}")
    out = []
    for b in rows:
        state = str(b.get("state") or b.get("status") or "").lower()
        number = b.get("number") or b.get("posting_id") or b.get("id")
        if state not in ("open", "claimable") or not number:
            continue
        price = b.get("price_usd") or b.get("reward_usd") or b.get("price") or b.get("amount")
        out.append({"url": f"https://gofrantic.com/bounties/{b.get('slug') or number}",
                    "title": str(b.get("title", ""))[:200],
                    "usd": float(price) if isinstance(price, (int, float)) else None,
                    "task": (f"Bounty {number}: {b.get('title', '')}\n"
                             f"{b.get('brief') or b.get('description') or b.get('summary') or ''}")[:6000]})
    return out

def connected():
    return bool(os.getenv("FRANTIC_KID") and os.getenv("FRANTIC_TOKEN"))

def submit(sent, work, url, approval, folder, post=http):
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
    claim = post("/claims", {"bounty": number, **who})
    if not claim.get("ok") or not claim.get("claim_id"):
        raise RuntimeError("claim refused")
    sent[url] = {"claim_id": claim["claim_id"], "status": "claimed, not delivered"}
    repo = os.getenv("GITHUB_REPOSITORY", "malikirtaza03325643246-create/Apex-ai")
    body = {"claim_id": claim["claim_id"], **who, "artifact_refs": [
        f"public_url=https://raw.githubusercontent.com/{repo}/main/earn/deliverables/{item['file']}"]}
    reply = post("/deliveries", body)
    if not reply.get("ok"):
        raise RuntimeError("delivery refused")
    sent[url]["status"] = "delivered, awaiting review"
    item["status"] = "delivered to Frantic, awaiting review"
    return str(claim["claim_id"])

def auto(state, work, sent, folder, on_submit, post=http):
    """Submit without asking only if the owner switched FRANTIC_AUTO on, and only
    drafts from a full-size cloud model (they already passed the quality check)."""
    if not connected():
        return "not connected: add FRANTIC_KID and FRANTIC_TOKEN"
    if os.getenv("FRANTIC_AUTO") != "true":
        return "connected; waiting for your approval on each draft"
    tasks = {x["url"]: x["task"] for w in state.values() for x in w["leads"] if x.get("task")}
    for url, item in work.items():
        if url.startswith("https://gofrantic.com/") and url in tasks and url not in sent \
                and item.get("file") and item.get("model") not in ("", None, "local"):
            on_submit(url, submit(sent, work, url, item["sha"], folder, post))
            return "submitted 1; awaiting Frantic review"  # one active claim at a time
    return "connected; nothing eligible to submit"
