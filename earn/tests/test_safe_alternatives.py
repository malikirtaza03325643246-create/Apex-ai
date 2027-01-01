"""Safe alternatives never turn a blocked task into an allowed one."""
import gates


def test_blocked_tasks_stay_blocked_when_alternative_exists():
    task = "Human-only task: record your voice and submit a selfie"
    assert gates.blocked(task)
    assert any(phrase in gates.safe_alternative(task) for phrase in ("Do not fake human presence", "Do not bypass identity checks"))


def test_wallet_and_payment_blocks_get_zero_spend_alternative():
    task = "Pay a gas deposit and sign the wallet transaction"
    assert gates.blocked(task)
    suggestion = gates.safe_alternative(task)
    assert "Do not sign or handle keys" in suggestion or "Skip any pay-to-work task" in suggestion


def test_ai_prohibition_is_not_bypassed():
    task = "No AI allowed; must be completed by a human"
    assert gates.blocked(task)
    assert "separate AI-permitted listing" in gates.safe_alternative(task)


def test_unknown_blocker_defaults_to_no_bypass():
    assert "Do not bypass" in gates.safe_alternative("unclassified restriction")
