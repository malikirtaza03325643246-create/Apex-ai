"""Bounded Python execution for bounty-specific code and supplied acceptance checks."""
from __future__ import annotations

MAX_SOURCE_CHARS = 30_000
MAX_CHECK_CHARS = 20_000


def run_python(solution: str, check: str, runner=None) -> dict:
    """Execute code in the repository's no-network, resource-limited Docker sandbox."""
    result = {"status": "NOT_RUN", "passed": False, "detail": ""}
    if not isinstance(solution, str) or not solution.strip() or len(solution) > MAX_SOURCE_CHARS:
        result["detail"] = "Solution is empty or exceeds the source-size limit."
        return result
    if not isinstance(check, str) or not check.strip() or len(check) > MAX_CHECK_CHARS:
        result["detail"] = "Acceptance check is empty or exceeds the test-size limit."
        return result
    try:
        if runner is None:
            import sandbox
            runner = sandbox.run
        passed, detail = runner(solution, check)
    except Exception as exc:
        result["detail"] = f"Sandbox failed: {type(exc).__name__}"
        return result
    result.update(
        status="PASSED" if passed is True else ("FAILED" if passed is False else "UNAVAILABLE"),
        passed=passed is True,
        detail=str(detail or "")[-600:],
    )
    return result
