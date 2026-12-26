"""Superteam Earn: the official agent API. Finds agent-eligible listings, drafts work,
and submits ONLY the draft the owner approves. A human claims any payout.
Docs: https://superteam.fun/skill.md

This repository is public, so the agent key, claim code and drafts are stored encrypted
with the SUPERTEAM_PASS secret."""
import hashlib, json, os, secrets, subprocess, urllib.parse, urllib.request
from datetime import datetime, timezone

import ai

BASE = "https://superteam.fun"
MIN_PASS = 20

def http(path, body=None, key=None):
    headers = {"User-Agent": "apex-earn", "Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(BASE + path, headers=headers,
                                 data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.load(r)

def crypt(text, decrypt=False):
    args = ["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "600000", "-md", "sha256",
            "-salt", "-a", "-A", "-pass", "env:SUPERTEAM_PASS"] + (["-d"] if decrypt else [])
    done = subprocess.run(args, input=text, capture_output=True, text=True)
    if done.returncode:
        raise ValueError("could not decrypt: wrong SUPERTEAM_PASS?" if decrypt else "encryption failed")
    return done.stdout

def passphrase_problem():
    value = os.getenv("SUPERTEAM_PASS", "")
    if not value:
        return "add the SUPERTEAM_PASS secret to enable"
    if len(value) < MIN_PASS:
        return f"SUPERTEAM_PASS must be at least {MIN_PASS} characters"
    return None

def url_of(slug):
    return f"{BASE}/earn/listing/{slug}"

def eligible(row, now):
    try:
        deadline = datetime.fromisoformat(row["deadline"].replace("Z", "+00:00"))
    except (KeyError, AttributeError, ValueError):
        return False
    return (row.get("agentAccess") in ("AGENT_ALLOWED", "AGENT_ONLY")
            and not row.get("winnersAnnouncedAt") and not row.get("isWinnersAnnounced")
            and deadline > now
            and str(row.get("region") or "Global").lower() in ("global", "pakistan")
            and bool(row.get("slug")))

def discover(fetch=http, now=None):
    data = fetch("/api/listings?take=200")
    rows = data if isinstance(data, list) else data.get("listings") or data.get("data") or []
    if not rows:
        raise RuntimeError("listing feed returned nothing")
    now = now or datetime.now(timezone.utc)
    print(f"Superteam: {len(rows)} listings, {sum(eligible(r, now) for r in rows)} open to this agent")
    access = [str(r.get("agentAccess", "MISSING")) for r in rows]
    print("Superteam agentAccess values: " + ", ".join(f"{v}={access.count(v)}" for v in sorted(set(access))))
    if set(access) == {"MISSING"}:
        raise RuntimeError("feed no longer says which listings allow agents")
    return [r for r in rows if eligible(r, now)]

def blocker(detail):
    """Why this listing needs the owner and cannot be drafted, or None."""
    if detail.get("eligibility"):
        return "asks eligibility questions only you can answer"
    if detail.get("compensationType") in ("range", "variable"):
        return "needs you to name a price"
    if detail.get("type") == "project":
        return "project application needs your Telegram and experience"
    return None

def credentials(folder, fetch=http):
    """Register one agent, once. Registration is authorised by setting SUPERTEAM_PASS."""
    path = folder / "superteam.enc"
    if path.exists():
        return json.loads(crypt(path.read_text(), decrypt=True))
    reply = fetch("/api/agents", {"name": "apex-earn-" + secrets.token_hex(3)})
    keep = {k: reply[k] for k in ("apiKey", "claimCode", "agentId")}
    folder.mkdir(exist_ok=True)
    path.write_text(crypt(json.dumps(keep)))
    return keep

def work(folder, items, done, fetch=http, execute=ai.execute):
    """Draft up to 2 new eligible listings. `items` is updated in place."""
    rows = discover(fetch)
    problem = passphrase_problem()
    for row in rows:
        items.setdefault(url_of(row["slug"]), {
            "title": str(row.get("title", row["slug"]))[:140], "slug": row["slug"],
            "reward": f"{row.get('rewardAmount') or '?'} {row.get('token') or ''}".strip(),
            "deadline": row["deadline"], "status": "found", "reason": "", "draft": ""})
    open_urls = {url_of(r["slug"]) for r in rows}
    if problem:
        return f"{len(open_urls)} open to agents; {problem}"
    if not open_urls:
        return "0 open to agents; not registering until one is"
    credentials(folder, fetch)
    if not os.getenv("GEMINI_API_KEY"):
        return f"{len(open_urls)} open to agents; no GEMINI_API_KEY"
    todo = [u for u in open_urls - done if items[u]["status"] == "found"][:2]
    for u in todo:
        item = items[u]
        detail = fetch("/api/listings/details/" + urllib.parse.quote(item["slug"]))
        why = blocker(detail)
        if why:
            item.update(status="needs you", reason=why)
            continue
        task = f"{detail.get('title')}\n{detail.get('description')}\n{detail.get('requirements', '')}"
        result = execute(task[:12000])
        item["reason"] = result["reason"]
        if result["deliverable"]:
            draft = result["deliverable"]
            item.update(status="awaiting your approval", listingId=detail["id"],
                        draft=crypt(draft), sha=hashlib.sha256(draft.encode()).hexdigest()[:12])
        else:
            item["status"] = "skipped"
    return f"{len(open_urls)} open to agents, {len(todo)} processed"

def submit(folder, items, url, approved_sha, done, fetch=http, now=None):
    """Send the exact draft the owner approved. Returns the platform's submission ID."""
    item = items.get(url)
    if not item or item["status"] != "awaiting your approval":
        raise ValueError("no draft is awaiting approval for that link")
    if url in done:
        raise ValueError("already submitted")
    if approved_sha.strip() != item["sha"]:
        raise ValueError("approval code does not match the current draft")
    if item["slug"] not in {r["slug"] for r in discover(fetch, now)}:
        raise ValueError("listing is closed or no longer open to agents")
    key = credentials(folder, fetch)["apiKey"]
    text = crypt(item["draft"], decrypt=True)
    reply = fetch("/api/agents/submissions/create",
                  {"listingId": item["listingId"], "link": "", "tweet": "", "otherInfo": text,
                   "eligibilityAnswers": [], "ask": None}, key)
    receipt = str(reply.get("id") or "")
    if not receipt:
        raise RuntimeError("no submission ID returned; not recorded")
    item.update(status="submitted", receipt=receipt)
    return receipt
