"""The orchestrator surfaces alternatives without bypassing hard gates."""
import agents


def test_blocked_task_returns_alternative_without_calling_ai():
    def forbidden_ai(*args, **kwargs):
        raise AssertionError("AI must not receive blocked task")

    task = agents.run(
        "Human-only task: record your voice",
        ask=forbidden_ai,
    )
    assert task["status"].startswith("blocked:")
    assert "alternative" in task
    assert "Do not fake human presence" in task["alternative"]
    assert task["deliverable"] == ""
