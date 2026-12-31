"""Fail-closed preparation pipeline for paid tasks.

This module creates reviewable local deliverables only after the opportunity
classifier has returned an explicit YES. It never claims, submits, signs, or
pays. A ready artifact is not a platform submission or a payment.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Callable, Any

MAX_TASK_CHARS = 20_000
MAX_DELIVERABLE_CHARS = 40_000


def prepare(
    *,
    url: str,
    task_text: str,
    eligibility: dict[str, Any],
    deliver: Callable[[str], dict[str, Any]],
    output_dir: str | Path,
) -> dict[str, Any]:
    """Generate and atomically save a deliverable only for an explicitly eligible task."""
    result = {"url": url, "status": "blocked", "reason": "", "file": "", "sha256": ""}
    if not isinstance(url, str) or not url.startswith("https://"):
        result["reason"] = "Invalid task URL."
        return result
    if not isinstance(eligibility, dict) or eligibility.get("eligible") != "YES":
        result["reason"] = "Eligibility is not explicitly YES; solver was not called."
        return result
    if not isinstance(task_text, str) or not task_text.strip():
        result["reason"] = "Task brief is empty."
        return result
    if len(task_text) > MAX_TASK_CHARS:
        result["reason"] = "Task brief exceeds the safe input limit."
        return result

    try:
        drafted = deliver(task_text)
    except Exception as exc:
        result["reason"] = f"Executor failed: {type(exc).__name__}"
        return result
    if not isinstance(drafted, dict) or not str(drafted.get("deliverable", "")).strip():
        result["reason"] = str((drafted or {}).get("reason", "No deliverable produced."))[:240] if isinstance(drafted, dict) else "Invalid executor response."
        return result
    if drafted.get("status") not in (None, "ready"):
        result["reason"] = str(drafted.get("reason") or drafted.get("status"))[:240]
        return result

    body = str(drafted["deliverable"]).strip()
    if len(body) > MAX_DELIVERABLE_CHARS:
        result["reason"] = "Deliverable exceeds the safe output limit."
        return result
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    name = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16] + ".md"
    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / name
    fd, temp_name = tempfile.mkstemp(prefix=".apex-", suffix=".tmp", dir=str(folder))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(body + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, destination)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)

    result.update(status="ready_for_review", reason=str(drafted.get("reason", ""))[:240],
                  file=name, sha256=digest, model=str(drafted.get("model", ""))[:80])
    return result

def prepare_code(*, url: str, solution: str, acceptance_check: str,
                 eligibility: dict[str, Any], output_dir: str | Path, runner=None) -> dict[str, Any]:
    """Run task code against acceptance checks in the locked-down sandbox.
    Persist source only after successful execution; this does not submit a PR.
    """
    result = {"url": url, "status": "blocked", "reason": "", "file": "", "sha256": ""}
    if not isinstance(url, str) or not url.startswith("https://"):
        result["reason"] = "Invalid task URL."
        return result
    if not isinstance(eligibility, dict) or eligibility.get("eligible") != "YES":
        result["reason"] = "Eligibility is not explicitly YES; code was not executed."
        return result
    try:
        import code_runner
        check = code_runner.run_python(solution, acceptance_check, runner=runner)
    except Exception as exc:
        result["reason"] = f"Code runner unavailable: {type(exc).__name__}"
        return result
    if not check["passed"]:
        result["reason"] = f"Code checks {check['status']}: {check['detail']}"[:240]
        return result
    body = ("# Verified task code\n\n## solution.py\n\n```python\n" + solution +
            "\n```\n\n## check.py\n\n```python\n" + acceptance_check + "\n```\n")
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    name = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16] + "-code.md"
    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / name
    fd, temp_name = tempfile.mkstemp(prefix=".apex-code-", suffix=".tmp", dir=str(folder))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, destination)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    result.update(status="code_verified_for_review", reason=check["detail"][:240],
                  file=name, sha256=digest, checks="PASSED")
    return result
