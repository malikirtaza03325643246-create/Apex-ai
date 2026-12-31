"""Unit tests for the independent, fail-closed verification gate."""
import unittest

from gates.verifier import (
    check_repo_ai_policy,
    evaluate_lead,
    verify_funding_and_rail,
)


class VerificationGateTests(unittest.TestCase):
    def test_missing_policy_files_are_unverified_not_allowed(self):
        status, _ = check_repo_ai_policy("owner/repo", fetch=lambda *args: (_ for _ in ()).throw(FileNotFoundError()))
        self.assertEqual(status, "UNVERIFIED")

    def test_explicit_ai_ban_blocks(self):
        def fetch(owner, repo, path):
            if path == "CONTRIBUTING.md":
                return "No AI-generated pull requests. Human-only contributions."
            raise FileNotFoundError(path)
        status, reason = check_repo_ai_policy("owner/repo", fetch=fetch)
        self.assertEqual(status, "BLOCKED")
        self.assertIn("CONTRIBUTING.md", reason)

    def test_explicit_ai_permission_allows(self):
        def fetch(owner, repo, path):
            if path == "CONTRIBUTING.md":
                return "AI-assisted contributions are permitted."
            raise FileNotFoundError(path)
        status, _ = check_repo_ai_policy("owner/repo", fetch=fetch)
        self.assertEqual(status, "ALLOWED")

    def test_policy_read_error_is_unverified(self):
        def fetch(owner, repo, path):
            raise PermissionError("private")
        status, _ = check_repo_ai_policy("owner/repo", fetch=fetch)
        self.assertEqual(status, "UNVERIFIED")

    def test_amount_in_html_or_platform_name_is_not_funding_proof(self):
        status, payout, amount = verify_funding_and_rail({
            "platform": "algora", "escrow_url": "https://algora.io/bounty/123"
        }, fetch_json=lambda url: "<html>$500 funded</html>")
        self.assertEqual((status, payout, amount), ("UNVERIFIED", "UNVERIFIED_PAYOUT_RAIL", 0.0))

    def test_funded_metadata_without_country_and_rail_stays_payout_unverified(self):
        metadata = {"status": "open", "funded": True, "amount_usd": 125}
        status, payout, amount = verify_funding_and_rail({
            "platform": "algora", "verification_url": "https://algora.io/api/bounty/123"
        }, fetch_json=lambda url: metadata)
        self.assertEqual(status, "FUNDING_VERIFIED")
        self.assertEqual(payout, "UNVERIFIED_PAYOUT_RAIL")
        self.assertEqual(amount, 125.0)

    def test_funded_and_explicit_pakistan_usdc_rail_pass_funding_and_payout(self):
        metadata = {
            "status": "active", "funded": True, "amount_usd": 75,
            "eligible_countries": ["PK"], "payout_rails": ["USDC"],
        }
        status, payout, amount = verify_funding_and_rail({
            "platform": "issuehunt", "verification_url": "https://issuehunt.io/api/bounty/7"
        }, fetch_json=lambda url: metadata)
        self.assertEqual((status, payout, amount), ("FUNDING_VERIFIED", "ELIGIBLE_CRYPTO_OR_GLOBAL_RAIL", 75.0))

    def test_wrong_host_is_rejected(self):
        status, payout, _ = verify_funding_and_rail({
            "platform": "algora", "verification_url": "https://example.com/bounty"
        }, fetch_json=lambda url: {"status": "open", "funded": True, "amount_usd": 20})
        self.assertEqual((status, payout), ("UNVERIFIED", "UNVERIFIED_PAYOUT_RAIL"))

    def test_evaluate_never_unlocks_on_incomplete_evidence(self):
        result = evaluate_lead(
            {"platform": "algora", "repo": "owner/repo", "url": "https://github.com/owner/repo/issues/1"},
            fetch_json=lambda url: {"status": "open", "funded": True, "amount_usd": 100},
            policy_fetch=lambda *args: (_ for _ in ()).throw(FileNotFoundError()),
        )
        self.assertFalse(result["ready_for_solver"])
        self.assertEqual(result["ai_permission"], "UNVERIFIED")
        self.assertEqual(result["pakistan_eligibility"], "UNVERIFIED_PAYOUT_RAIL")


if __name__ == "__main__":
    unittest.main()
