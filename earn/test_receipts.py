"""Regression tests for PR and payment receipt tracking."""
import unittest

import receipts


class ReceiptTrackingTests(unittest.TestCase):
    def test_parse_only_canonical_github_pr(self):
        self.assertEqual(receipts.parse_pr_url("https://github.com/acme/tool/pull/42"), ("acme", "tool", 42))
        self.assertIsNone(receipts.parse_pr_url("https://evil.example/acme/tool/pull/42"))
        self.assertIsNone(receipts.parse_pr_url("https://github.com/acme/tool/issues/42"))

    def test_open_pr_and_successful_checks(self):
        def fake(url):
            if url.endswith("/pulls/7"):
                return {"html_url": "https://github.com/acme/tool/pull/7", "state": "open",
                        "merged": False, "head": {"sha": "abc"}}
            return {"check_runs": [{"conclusion": "success"}, {"conclusion": "skipped"}]}
        got = receipts.inspect_pull_request("https://github.com/acme/tool/pull/7", fetch_json=fake)
        self.assertEqual(got["submission_status"], "PR_OPEN")
        self.assertEqual(got["checks_status"], "SUCCESS")
        self.assertFalse(got["merged"])

    def test_merged_pr_does_not_claim_bounty_award(self):
        def fake(url):
            if url.endswith("/pulls/8"):
                return {"html_url": "https://github.com/acme/tool/pull/8", "state": "closed",
                        "merged": True, "merged_at": "2026-12-31T00:00:00Z", "head": {"sha": "def"}}
            return {"check_runs": []}
        got = receipts.track("https://github.com/acme/tool/pull/8", fetch_json=fake)
        self.assertEqual(got["pr"]["submission_status"], "PR_MERGED")
        self.assertEqual(got["bounty_award_status"], "UNVERIFIED")
        self.assertEqual(got["payment"]["payment_status"], "NOT_CHECKED")

    def test_payment_requires_positive_verified_amount(self):
        good = receipts.verify_base_usdc("0xabc", "0xwallet",
                                         usdc_received=lambda tx, wallet: 12.5)
        bad = receipts.verify_base_usdc("0xabc", "0xwallet",
                                        usdc_received=lambda tx, wallet: 0)
        self.assertEqual(good["payment_status"], "VERIFIED_BASE_USDC")
        self.assertEqual(good["amount_usdc"], "12.5")
        self.assertEqual(bad["payment_status"], "UNVERIFIED")

    def test_invalid_pr_is_not_claimed_as_submitted(self):
        got = receipts.inspect_pull_request("https://example.com/not-a-pr")
        self.assertEqual(got["submission_status"], "UNVERIFIED")


if __name__ == "__main__":
    unittest.main()
