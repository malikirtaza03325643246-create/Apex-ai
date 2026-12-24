#!/usr/bin/env python3
"""Free public-feed scout for Apex AI. Read-only: never claims or submits work."""
import json, urllib.request, datetime, pathlib, re

FEED = "https://api.taskmarket.dev/api/tasks?chainId=8453&status=open&mode=bounty&sort=newest&limit=50"
OUT = pathlib.Path("reports")
OUT.mkdir(exist_ok=True)
now = datetime.datetime.now(datetime.timezone.utc)

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent":"ApexAI-FreeOpportunityScout/1.1","Accept":"application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))

def find_tasks(obj):
    """Taskmarket feed records use description/referenceCode, not title/name."""
    found = []
    if isinstance(obj, list):
        for item in obj:
            found.extend(find_tasks(item))
    elif isinstance(obj, dict):
        if ("description" in obj and ("referenceCode" in obj or "reward" in obj) and "chainId" in obj):
            found.append(obj)
        else:
            for value in obj.values():
                if isinstance(value, (dict, list)):
                    found.extend(find_tasks(value))
    return found

def iso_expired(value):
    if not value: return None
    try:
        dt = datetime.datetime.fromisoformat(str(value).replace("Z","+00:00"))
        if dt.tzinfo is None: dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt <= now
    except Exception:
        return None

def main():
    lines = ["# Apex AI — Free opportunity scan", "", f"Checked: {now.isoformat()}", "",
             "Read-only scan. A listing is not an accepted task or earned payment.", ""]
    data = fetch(FEED)
    tasks = find_tasks(data)
    seen, rows = set(), []
    for task in tasks:
        desc = str(task.get("description") or "").strip()
        ref = str(task.get("referenceCode") or task.get("id") or "unknown")
        if ref in seen: continue
        seen.add(ref)
        title = next((line.strip() for line in desc.splitlines() if line.strip()), ref)
        reward = task.get("netReward") or task.get("reward") or ""
        expiry = task.get("expiryTime") or task.get("deadline") or ""
        blockers = []
        if not reward: blockers.append("reward missing")
        expired = iso_expired(expiry)
        if expired is True: blockers.append("expired")
        elif expired is None: blockers.append("deadline missing/unclear")
        low = desc.lower()
        for terms, label in [
            (("kyc","identity verification","proof of humanity","human verification"),"identity/human verification"),
            (("deposit","stake","staking"),"deposit/staking"),
            (("wallet signature","sign transaction","connect wallet"),"wallet action"),
            (("twitter","x.com","post on x","publish on x"),"public social post"),
            (("video","voice","audio recording","selfie","camera check"),"media/camera task"),
        ]:
            if any(term in low for term in terms): blockers.append(label)
        rows.append({
            "ref": ref, "title": title, "reward_raw_units": str(reward),
            "expiry": expiry, "submissions": task.get("submissionCount", 0),
            "awards": task.get("awardCount", 0), "status": task.get("status","open"),
            "blockers": sorted(set(blockers)), "description": desc
        })
    rows.sort(key=lambda x: (bool(x["blockers"]), x["submissions"], -int(x["reward_raw_units"] or 0)))
    lines += [f"Records inspected: {len(rows)}", ""]
    if not rows:
        lines.append("No Taskmarket task records were found in the returned feed.")
    for row in rows:
        lines += [
            f"## {row['title'][:120]}",
            f"- Reference: {row['ref']}",
            f"- Status: {row['status']}",
            f"- Reward: {row['reward_raw_units']} raw feed units (not converted to USD)",
            f"- Deadline: {row['expiry'] or 'not stated'}",
            f"- Existing submissions / awards: {row['submissions']} / {row['awards']}",
            f"- Screening flags: {', '.join(row['blockers']) if row['blockers'] else 'no keyword flag; read full terms before acting'}",
            f"- Task description: {row['description'][:1400].replace(chr(10), ' ')}",
            ""
        ]
    lines += ["This scanner does not claim, submit, sign, post, or earn funds."]
    (OUT/"latest.json").write_text(json.dumps({"checked_at":now.isoformat(),"records":rows},ensure_ascii=False,indent=2),encoding="utf-8")
    (OUT/"latest.md").write_text("\n".join(lines),encoding="utf-8")
    print("\n".join(lines))

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        message = f"Feed scan failed: {type(exc).__name__}: {exc}"
        (OUT/"latest.md").write_text(message+"\n",encoding="utf-8")
        print(message)
        raise SystemExit(1)
