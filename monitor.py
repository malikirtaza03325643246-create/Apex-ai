#!/usr/bin/env python3
"""Read-only Taskmarket Base bounty feed monitor; never claims or submits tasks."""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

FEED_URL = os.getenv(
    "TASK_FEED_URL",
    "https://api.taskmarket.dev/api/tasks?chainId=8453&status=open&mode=bounty&sort=reward_desc&limit=50",
)

def fetch():
    """Read up to five reward-ranked pages; never claims or submits anything."""
    from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
    parts = urlsplit(FEED_URL)
    params = dict(parse_qsl(parts.query, keep_blank_values=True))
    params.setdefault("chainId", "8453")
    params.setdefault("status", "open")
    params.setdefault("mode", "bounty")
    params.setdefault("sort", "reward_desc")
    params.setdefault("limit", "50")
    collected, cursor = [], None
    for _ in range(5):
        page_params = dict(params)
        if cursor:
            page_params["cursor"] = cursor
        else:
            page_params.pop("cursor", None)
        url = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(page_params), ""))
        req = urllib.request.Request(url, headers={"User-Agent": "Apex-AI-readonly-monitor/1.0"})
        with urllib.request.urlopen(req, timeout=30) as response:
            if response.status != 200:
                raise RuntimeError(f"Feed returned HTTP {response.status}")
            payload = json.loads(response.read().decode("utf-8"))
        rows = find_tasks(payload)
        collected.extend(rows)
        envelope = payload if isinstance(payload, dict) else {}
        nested = envelope.get("data") if isinstance(envelope.get("data"), dict) else {}
        cursor = envelope.get("nextCursor") or nested.get("nextCursor")
        if not cursor or not rows:
            break
    return {"tasks": collected}

def find_tasks(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("tasks", "data", "results", "items"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
        if isinstance(payload.get("data"), dict):
            for key in ("tasks", "results", "items"):
                value = payload["data"].get(key)
                if isinstance(value, list):
                    return value
    return []

def first(item, *keys):
    for key in keys:
        value = item.get(key)
        if value not in (None, ""):
            return value
    return "Not provided"

def screen(task):
    title = str(first(task, "title", "name", "taskTitle"))
    desc = str(first(task, "description", "details", "summary"))
    text = (title + " " + desc).lower()
    reasons = []
    if any(word in text for word in ("deposit", "bond", "purchase", "buy tokens", "stake first")):
        reasons.append("upfront spend/deposit language — skip pending manual review")
    if any(word in text for word in ("tap required", "tap-gated", "identity verification", "kyc required")):
        reasons.append("eligibility/account gate")
    reward = first(task, "reward", "prize", "amount")
    deadline = first(task, "deadline", "expiresAt", "dueDate")
    if reward == "Not provided":
        reasons.append("reward not clearly stated")
    if isinstance(reward, dict) and not any(k in reward for k in ("currency", "token", "symbol", "unit", "denomination")):
        reasons.append("reward denomination unclear")
    status = "REVIEW"
    if reasons:
        status = "CONDITIONAL / SKIP"
    return status, reasons, title, desc, reward, deadline

def main():
    payload = fetch()
    tasks = find_tasks(payload)
    now = datetime.now(timezone.utc)
    lines = [
        "# Apex — Taskmarket Base feed report",
        "",
        f"Generated: {now.isoformat()}",
        f"Feed: {FEED_URL}",
        f"Listings returned: {len(tasks)}",
        "",
        "> Read-only screening. No task was claimed, submitted, signed, or paid by this workflow.",
        "",
    ]
    if not tasks:
        lines += ["No listings were returned by the feed.", ""]
    for index, task in enumerate(tasks, 1):
        if not isinstance(task, dict):
            continue
        status, reasons, title, desc, reward, deadline = screen(task)
        url = first(task, "url", "taskUrl", "link")
        task_id = first(task, "id", "taskId", "slug")
        chain = first(task, "chainId", "chain", "network")
        lines += [
            f"## {index}. {title}",
            f"- Status: **{status}**",
            f"- ID: {task_id}",
            f"- URL: {url}",
            f"- Chain: {chain}",
            f"- Reward (raw as listed): {json.dumps(reward, ensure_ascii=False) if isinstance(reward, (dict, list)) else reward}",
            f"- Deadline: {deadline}",
            f"- Description: {desc}",
            f"- Review notes: {'; '.join(reasons) if reasons else 'No automatic red flags detected; manual eligibility and effort review still required.'}",
            "",
        ]
    report = "\n".join(lines)
    print(report)
    summary_path = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as handle:
            handle.write(report)
    os.makedirs("reports", exist_ok=True)
    with open("reports/latest-report.md", "w", encoding="utf-8") as handle:
        handle.write(report)
    with open("reports/latest-feed.json", "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Monitor failed safely: {exc}", file=sys.stderr)
        sys.exit(1)
