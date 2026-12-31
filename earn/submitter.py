"""Create an external GitHub pull request from an explicitly prepared patch.

Requires a GitHub token with contents:write and pull_requests:write on the target repo.
This module never claims a bounty, merges a PR, or signs/pays anything.
"""
from __future__ import annotations
import base64, json, os, re, urllib.error, urllib.parse, urllib.request

API = "https://api.github.com"

def _request(method, url, token, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "Apex-AI-External-PR-Submitter",
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            raw = response.read()
            return json.loads(raw.decode()) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"GitHub API {exc.code}: {detail}") from None

def submit_pull_request(*, repository, issue_url, title, body, files, base="main", token=None, request=_request):
    """Push a prepared set of text files to a new branch and open a PR.

    `files` is a mapping of safe relative repo paths to UTF-8 text. Caller must
    supply a task-specific patch and pass all eligibility/policy checks first.
    """
    token = token or os.getenv("EXTERNAL_GITHUB_TOKEN", "")
    result = {"status": "BLOCKED", "pr_url": "", "branch": "", "reason": ""}
    if not token:
        result["reason"] = "EXTERNAL_GITHUB_TOKEN is not configured; no external repository was changed."
        return result
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", str(repository or "")):
        result["reason"] = "Target repository must be OWNER/REPO."
        return result
    parsed = urllib.parse.urlparse(str(issue_url or ""))
    if parsed.scheme != "https" or parsed.hostname != "github.com":
        result["reason"] = "Task reference must be a public GitHub HTTPS URL."
        return result
    if not isinstance(files, dict) or not files or len(files) > 20:
        result["reason"] = "Provide 1-20 prepared text files."
        return result
    for path, text in files.items():
        if (not isinstance(path, str) or path.startswith("/") or ".." in path.split("/")
                or not re.fullmatch(r"[A-Za-z0-9_.\-/]+", path)
                or not isinstance(text, str) or not text.strip() or len(text) > 100000):
            result["reason"] = "Unsafe path or empty/oversized file content; nothing submitted."
            return result
    try:
        owner, name = repository.split("/", 1)
        root = f"{API}/repos/{owner}/{name}"
        repo_info = request("GET", root, token)
        default = base or repo_info.get("default_branch") or "main"
        ref = request("GET", root + "/git/ref/heads/" + urllib.parse.quote(default, safe=""), token)
        base_sha = ref["object"]["sha"]
        branch = "apex-ai/" + re.sub(r"[^a-z0-9-]", "-", str(title).lower())[:32].strip("-")
        branch += "-" + base_sha[:7]
        request("POST", root + "/git/refs", token, {"ref": "refs/heads/" + branch, "sha": base_sha})
        for path, text in files.items():
            request("PUT", root + "/contents/" + urllib.parse.quote(path, safe="/"), token, {
                "message": "Add solution for verified bounty task", "content": base64.b64encode(text.encode()).decode(),
                "branch": branch,
            })
        pr = request("POST", root + "/pulls", token, {
            "title": str(title)[:200],
            "head": branch,
            "base": default,
            "body": str(body)[:6000] + "\\n\\nTask reference: " + str(issue_url),
        })
        result.update(status="SUBMITTED", pr_url=pr.get("html_url", ""), branch=branch,
                      reason="GitHub accepted the pull-request creation request.")
    except Exception as exc:
        result["reason"] = f"Submission failed: {type(exc).__name__}: {str(exc)[:350]}"
    return result
