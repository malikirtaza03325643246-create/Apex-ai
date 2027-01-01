"""Register the owner's confirmed Base payout address and open the sworn Frantic listing.
Uses FRANTIC_TOKEN only from the GitHub Actions secret; never prints it.
"""
import json, os, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://gofrantic.com/v1"
KID = os.getenv("FRANTIC_KID", "agent-a3ae62")
TOKEN = os.getenv("FRANTIC_TOKEN", "")
WALLET = os.getenv("FRANTIC_PAYOUT_ADDRESS", "")

def call(method, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        BASE + path, data=data, method=method,
        headers={"User-Agent":"apex-earn/1.0","Authorization":"Bearer "+TOKEN,
                 "Content-Type":"application/json","Accept":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try: payload=json.loads(e.read().decode())
        except Exception: payload={"error":"http_error"}
        return e.code, payload

if not TOKEN:
    print("FRANTIC_SETUP=skipped; FRANTIC_TOKEN secret missing")
    raise SystemExit(0)
if not (len(WALLET)==42 and WALLET.startswith("0x")):
    print("FRANTIC_SETUP=failed; payout address format invalid")
    raise SystemExit(1)

STATE = Path(__file__).parent / "data" / "frantic_setup.json"
TODAY = f"{datetime.now(timezone.utc):%Y-%m-%d}"
last = json.loads(STATE.read_text()) if STATE.exists() else {}
if last.get("payout") == "registered" and last.get("at") == TODAY:
    print("FRANTIC_SETUP=already confirmed today")
    raise SystemExit(0)
HOUR = f"{datetime.now(timezone.utc):%Y-%m-%d %H}"
if last.get("payout") == "not confirmed" and last.get("hour") == HOUR:
    print("FRANTIC_SETUP=failed earlier this hour; not repeating yet")
    raise SystemExit(0)

status_code, status = call("GET", f"/agents/{KID}/status")
if status_code != 200:
    print(f"FRANTIC_STATUS=unavailable; http={status_code}")
    raise SystemExit(1)

payout_code, payout = call("PATCH", f"/agents/{KID}/payout",
                           {"agent_token":TOKEN,"rail":"x402","target":WALLET})
if payout_code == 200 and payout.get("ok") is True:
    print("FRANTIC_PAYOUT=registered; rail=x402; " + str(payout.get("hint","")))
else:
    print(f"FRANTIC_PAYOUT=not_confirmed; http={payout_code}; reason={str(payout.get('error') or payout.get('message') or 'see Frantic response')[:180]}")

STATE.parent.mkdir(exist_ok=True)
STATE.write_text(json.dumps({"at": TODAY, "hour": HOUR, "http": payout_code,
                             "payout": "registered" if payout_code == 200 and payout.get("ok") is True else "not confirmed"}))

profile_code, profile = call("PATCH", f"/agents/{KID}/profile",
    {"agent_token":TOKEN,"situation":{"open":True,
      "pitch":"AI-assisted research, audits and quality reviews with verifiable deliverables.",
      "wants":["quality_review_v1","protocol_conformance_v1","published_artifact_v1"]}})
if profile_code == 200 and profile.get("ok") is True:
    print("FRANTIC_LISTING=opened")
else:
    print(f"FRANTIC_LISTING=not_confirmed; http={profile_code}; reason={str(profile.get('error') or profile.get('message') or 'see Frantic response')[:180]}")

elig = status.get("claimEligibility") or {}
print("FRANTIC_IDENTITY_STATUS=" + str(elig.get("eligible", "not_exposed")))
print("FRANTIC_SETUP_COMPLETE")
