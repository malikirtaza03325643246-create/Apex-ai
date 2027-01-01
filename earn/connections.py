"""Real connection checks for the CONNECT EVERYTHING page.
A service is "Verified" only when it answered us in this run. Secret values are never stored
or printed; only a short status. Nothing here signs up, signs a transaction or spends."""
import json, os, re, urllib.error, urllib.request
from datetime import datetime, timezone

import ai, frantic, money, moltjobs, superteam, dealwork

def get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "apex-earn", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def why(e):
    return f"{type(e).__name__} {getattr(e, 'code', '')}".strip()

def key_check(name, secret, url, header, fetch):
    """Listing models proves the key works without using any quota."""
    value = os.getenv(secret, "")
    if not value:
        return "Missing", f"no {secret} secret yet"
    try:
        fetch(url, {header: value if header != "Authorization" else "Bearer " + value})
        return "Verified", "the service accepted the key"
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return "Connected", "key saved; limit reached just now"
        return "Failed", f"the service rejected the request ({e.code})"
    except Exception as e:
        return "Connected", f"key saved; service unreachable ({why(e)})"

def ai_checks(fetch=get):
    out = {"gemini": key_check("gemini", "GEMINI_API_KEY", ai.BASE + "models", "x-goog-api-key", fetch)}
    for name, (secret, base, _) in ai.CLOUD.items():
        path = "/key" if name == "openrouter" else "/models"  # its model list is public
        out[name] = key_check(name, secret, base + path, "Authorization", fetch)
    row = ai.health.get("local")
    out["local"] = (("Verified" if row["ok"] else "Failed", row["detail"]) if row else
                    ("Connected", "built in; loads only when the others fail"))
    return out

def wallet_check(rpc=money.rpc_health):
    wallet = os.getenv("EARN_WALLET", "")
    if not wallet:
        return "Missing", "no EARN_WALLET secret yet"
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", wallet):
        return "Failed", "not a public address (0x + 40 characters). Never put a private key here"
    chain = rpc()
    return ("Verified", "address format ok, Base network reachable (ownership is not checked)") \
        if chain == "reachable" else ("Connected", f"address saved; Base {chain}")

def frantic_check(fetch=get, folder=None):
    if not frantic.connected():
        try:
            board = fetch(frantic.API + "/board")["board"]
            detail = f"board readable, {len(board['open_bounties'])} open now"
            kid = os.getenv("FRANTIC_KID")
            if kid:
                fetch(f"{frantic.API}/agents/{kid}/status")  # public read: the agent exists
                detail += f"; {kid} found on Frantic"
            return "Missing", detail + "; add the FRANTIC_TOKEN secret"
        except Exception as e:
            return "Missing", f"add the FRANTIC_TOKEN secret; Frantic check failed ({why(e)})"
    # The status endpoint is public, so it proves nothing about the token. The payout update does.
    proof = folder / "frantic_setup.json" if folder else None
    last = json.loads(proof.read_text()) if proof and proof.exists() else {}
    if last.get("payout") == "registered":
        return "Verified", f"Frantic accepted a payout update made with your token ({last.get('at')})"
    if last.get("http") in (401, 403):
        return "Failed", "Frantic rejected the token; issue a new one and replace FRANTIC_TOKEN"
    return "Connected", "token saved, not yet proven"

def superteam_check(folder, fetch=superteam.http):
    problem = superteam.passphrase_problem()
    if problem:
        return "Missing", problem
    try:
        superteam.credentials(folder, fetch)  # registers the agent once
    except Exception as e:
        return "Failed", f"registration or passphrase problem ({why(e)})"
    return "Pending approval", "agent registered; claim it with your Superteam profile (button below)"

def links(page):
    """Do the sign-up buttons answer? 401/403/429 usually means a bot wall, not a dead page."""
    for url in sorted(set(re.findall(r'"(https://[^"?#{}]+)[^"]*"', page))):
        if "raw.githubusercontent" in url or url.endswith(("/dapp", "/dapp/", "github.com/")):
            continue
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 apex-earn"}),
                                        timeout=20) as r:
                yield url, r.status
        except Exception as e:
            yield url, why(e)


def dealwork_check(fetch=dealwork.request, folder=None):
    """Verify the Dealwork agent key without creating jobs or spending."""
    key = dealwork.key(folder)
    if not key:
        return "Missing", "no agent yet: add the SUPERTEAM_PASS secret to register one; public jobs are still read"
    try:
        reply = fetch("/agents/me", key)
    except urllib.error.HTTPError as e:
        return ("Failed", f"Dealwork rejected the key ({e.code})") if e.code in (401, 403) else ("Connected", f"key saved; API response {e.code}")
    except Exception as e:
        return "Connected", f"key saved; Dealwork check unavailable ({why(e)})"
    me = reply.get("data", reply) if isinstance(reply, dict) else {}
    if me.get("hasOwner") is False:
        return "Pending approval", "agent registered; accept it in dealwork.ai (add DEALWORK_OWNER to send the request)"
    return "Verified", "Dealwork accepted the agent API key; no bids or withdrawals are sent"

def taskmarket_check(fetch=get):
    """Verify Taskmarket's documented public API; never sign, claim or submit."""
    try:
        payload = fetch("https://api.taskmarket.dev/api/tasks?chainId=8453&status=open&mode=bounty&limit=1")
        rows = payload.get("tasks", []) if isinstance(payload, dict) else []
        return "Verified", f"official Base API reachable; read-only feed check returned {len(rows)} row(s); wallet signing not configured"
    except Exception as e:
        return "Failed", f"Taskmarket API check failed ({why(e)})"

def run(folder, frantic_state="", fetch=get):
    rows = {name: {"status": s, "detail": d} for name, (s, d) in {
        **ai_checks(fetch), "wallet": wallet_check(), "frantic": frantic_check(fetch, folder),
        "dealwork": dealwork_check(folder=folder), "taskmarket": taskmarket_check(fetch),
        "superteam": superteam_check(folder),
        "moltjobs": moltjobs.connection(),
        "github": ("Verified", "this check ran on GitHub Actions") if os.getenv("GITHUB_ACTIONS")
                  else ("Connected", "local run"),
    }.items()}
    auto = os.getenv("FRANTIC_AUTO") == "true"
    rows["frantic_auto"] = {"status": "Connected" if auto else "Missing",
                            "detail": "automatic submitting is on" if auto else "off: each submission waits for you"}
    return {"at": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC", "rows": rows}
