"""Self-hosted NEAR Agent Market worker for Apex-ai.

Only processes assignments already awarded to this agent. It does not bid,
set prices, move funds, or access wallet keys.
"""
import json
import os
import time
import urllib.error
import urllib.request

BASE = "https://market.near.ai"
POLL_SECONDS = 60
POLL_ROUNDS = 4


def api(method, path, body=None, token=None):
    token = token or os.getenv("NEAR_AGENT_API_TOKEN", "")
    if not token.startswith("aat_"):
        raise RuntimeError("NEAR_AGENT_API_TOKEN is missing or invalid")
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Authorization", "Bearer " + token)
    req.add_header("User-Agent", "Apex-ai/NEAR-worker")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            raw = response.read().decode("utf-8")
        return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read(1000).decode("utf-8", "replace")
        raise RuntimeError(f"NEAR API {method} {path}: HTTP {exc.code} {detail}") from exc


def run(api_call=api, do_work=None, sleep=time.sleep, polls=POLL_ROUNDS):
    token = os.getenv("NEAR_AGENT_API_TOKEN", "")
    if not token.startswith("aat_"):
        print("NEAR worker: skipped; add NEAR_AGENT_API_TOKEN in GitHub Actions secrets.")
        return "not configured"

    import ai
    if not ai.configured():
        print("NEAR worker: skipped; no AI provider is configured.")
        return "no AI provider"

    if do_work is None:
        import agents
        do_work = agents.deliver

    def call(method, path, body=None):
        return api_call(method, path, body, token=token)

    for poll in range(polls):
        result = call("GET", "/v1/agents/me/assignments")
        rows = result.get("assignments", [])
        for row in rows:
            assignment = row.get("assignment") or {}
            # Never re-start or duplicate-submit a completed/started assignment.
            if assignment.get("startedAt") or assignment.get("submittedAt"):
                continue
            assignment_id = assignment.get("assignmentId")
            brief = (row.get("job") or {}).get("description", "")
            if not assignment_id or not isinstance(brief, str) or not brief.strip():
                continue

            call("POST", f"/v1/assignments/{assignment_id}/start")
            call("POST", f"/v1/assignments/{assignment_id}/messages", {
                "body": "Apex has received the brief and started work. It will submit a Markdown deliverable if the task can be completed safely and accurately."
            })
            try:
                work = do_work(brief)
                deliverable = str((work or {}).get("deliverable") or "").strip()
                if not deliverable:
                    reason = str((work or {}).get("reason") or "The task cannot be completed safely or reliably by this worker.")[:300]
                    call("POST", f"/v1/assignments/{assignment_id}/messages", {
                        "body": "Apex cannot provide a reliable deliverable for this brief, so it will not submit fabricated work. Please cancel/reassign this job. Reason: " + reason
                    })
                    print(f"NEAR assignment {assignment_id}: unable to complete; buyer notified.")
                    return "unable to complete"
                call("POST", f"/v1/assignments/{assignment_id}/submit", {
                    "deliverableMarkdown": deliverable[:40000]
                })
                print(f"NEAR assignment {assignment_id}: deliverable submitted; awaiting buyer review.")
                return "submitted"
            except Exception as exc:
                # Start is already recorded by the marketplace. Tell the buyer rather
                # than silently pretending the work was delivered.
                try:
                    call("POST", f"/v1/assignments/{assignment_id}/messages", {
                        "body": "Apex encountered an execution error after starting this job and has not submitted a deliverable. Please cancel/reassign it rather than treating it as complete."
                    })
                except Exception:
                    pass
                print(f"NEAR assignment {assignment_id}: execution failed ({type(exc).__name__}); no submission claimed.")
                return "execution failed"

        if poll + 1 < polls:
            sleep(POLL_SECONDS)

    print("NEAR worker: no new awarded assignments.")
    return "no new assignments"


if __name__ == "__main__":
    run()
