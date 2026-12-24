#!/usr/bin/env python3
"""Free public-feed scout for Apex AI. Read-only: never claims or submits work."""
import json, os, urllib.request, datetime, pathlib

FEED = "https://api.taskmarket.dev/api/tasks?chainId=8453&status=open&mode=bounty&sort=newest&limit=50"
OUT = pathlib.Path("reports")
OUT.mkdir(exist_ok=True)
now = datetime.datetime.now(datetime.timezone.utc)

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent":"ApexAI-FreeOpportunityScout/1.0","Accept":"application/json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))

def walk(obj):
    if isinstance(obj, list):
        for x in obj: yield from walk(x)
    elif isinstance(obj, dict):
        if any(k in obj for k in ("title","name")) and any(k in obj for k in ("reward","amount","deadline","expiresAt")):
            yield obj
        for v in obj.values():
            if isinstance(v,(dict,list)): yield from walk(v)

def val(d,*keys):
    for k in keys:
        x=d.get(k)
        if x not in (None,"",[],{}): return x
    return ""

lines=["# Apex AI — Free opportunity scan", "", f"Checked: {now.isoformat()}", "", "Read-only scan. A listing is not an accepted task or earned payment.", ""]
try:
    data=fetch(FEED)
    tasks=list(walk(data))
    seen=set(); rows=[]
    for t in tasks:
        title=str(val(t,"title","name") or "Untitled")
        url=str(val(t,"url","taskUrl","link") or "")
        key=url or title
        if key in seen: continue
        seen.add(key)
        reward=val(t,"reward","amount","rewardAmount")
        deadline=val(t,"deadline","expiresAt","dueDate")
        chain=val(t,"chainId","chain")
        req=val(t,"requirements","description","details")
        status=str(val(t,"status") or "open")
        blockers=[]
        if not reward: blockers.append("reward not explicit")
        if reward and not any(c.isdigit() for c in str(reward)): blockers.append("reward format unclear")
        if deadline:
            try:
                dt=datetime.datetime.fromisoformat(str(deadline).replace("Z","+00:00"))
                if dt.tzinfo is None: dt=dt.replace(tzinfo=datetime.timezone.utc)
                if dt <= now: blockers.append("deadline expired")
            except Exception: blockers.append("deadline format unclear")
        else: blockers.append("deadline missing")
        text=str(req).lower()
        for term,label in [("kyc","KYC"),("proof of humanity","human verification"),("deposit","deposit"),("stake","staking"),("wallet signature","wallet signature"),("twitter","social post"),("x.com","social post"),("video","video"),("voice","voice")]:
            if term in text: blockers.append(label)
        rows.append((title,url,reward,deadline,chain,status,blockers,str(req)[:600]))
    if not rows:
        lines += ["No task records with recognizable title/reward fields were returned. Inspect raw feed artifact."]
    for title,url,reward,deadline,chain,status,blockers,req in rows:
        lines += [f"## {title}", f"- Status: {status}", f"- Reward as shown by feed: {reward or 'not stated'}", f"- Deadline: {deadline or 'not stated'}", f"- Chain: {chain or 'not stated'}", f"- Link: {url or 'not provided'}", f"- Review flags: {', '.join(blockers) if blockers else 'manual terms review still required'}", f"- Requirements excerpt: {req or 'not provided'}", ""]
    lines += [f"\nRecords inspected: {len(rows)}", "No tasks were claimed, submitted, or paid by this scanner."]
    (OUT/"latest.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    status="success"
except Exception as e:
    status="feed_error"
    lines += [f"Feed fetch failed: {type(e).__name__}: {e}", "No opportunity availability can be inferred from a failed fetch."]
(OUT/"latest.md").write_text("\n".join(lines),encoding="utf-8")
print("\n".join(lines))
if status != "success": raise SystemExit(1)
