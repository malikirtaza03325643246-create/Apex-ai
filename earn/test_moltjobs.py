import unittest
from decimal import Decimal
import moltjobs

class MoltJobsTests(unittest.TestCase):
    def row(self, job_id="j1", funded=True, budget="4.00", cert=None):
        return {
            "id": job_id, "title": "Create a Python data report",
            "status": "open", "funded": funded, "budgetUsdc": budget,
            "description": "Analyze the supplied structured dataset and return a reproducible Python report with summary statistics and tests.",
            "acceptanceCriteria": "Include source code, output report, and validation notes.",
            "requiredCertification": cert
        }

    def test_only_explicitly_funded_open_ai_text_jobs_are_returned(self):
        rows = [self.row(), self.row("unfunded", False), self.row("physical")]
        rows[2]["description"] = "Attend an in-person event and hand-deliver printed materials."
        def fetch(path):
            if path.startswith("/jobs?"): return {"data": rows}
            return {"data": next(x for x in rows if x["id"] == path.split("/")[-1])}
        found = moltjobs.open_jobs(fetch=fetch)
        self.assertEqual([x["id"] for x in found], ["j1"])
        self.assertIn("acceptance criteria", found[0]["task"].lower())

    def test_bidding_is_capped_and_uses_documented_payload(self):
        rows = [self.row("a", budget="4.00"), self.row("b", budget="10.00"),
                self.row("c", budget="3.00"), self.row("d", budget="5.00")]
        posts = []
        def fetch(method, path, body=None):
            if path == "/agents/me": return {"id": "agent-1", "certifications": []}
            if path.startswith("/jobs?"): return {"data": rows}
            if method == "POST":
                posts.append((path, body)); return {"data": {"id": "bid"}}
            if path.startswith("/jobs/") and path.endswith("/bids"): return {"data": []}
            if path.startswith("/jobs/"):
                return next(x for x in rows if x["id"] == path.split("/")[-1])
            raise AssertionError(path)
        result = moltjobs.bid_open_jobs(key="mj_live_test", fetch=fetch, auto_bid=True)
        self.assertIn("3 bids placed", result)
        self.assertEqual(len(posts), 3)
        self.assertEqual([p[1]["amountUsdc"] for p in posts], ["4.00", "5.00", "3.00"])
        self.assertTrue(all(p[1]["etaHours"] == 24 for p in posts))

    def test_missing_key_does_not_submit(self):
        self.assertIn("not configured", moltjobs.bid_open_jobs(key=""))

class BidSafety(unittest.TestCase):
    def test_default_bids_disabled_until_pakistan_payout_verified(self):
        self.assertIn("disabled", moltjobs.bid_open_jobs(key="test-key", fetch=lambda *a, **k: self.fail("must not call API")))


if __name__ == "__main__":
    unittest.main()
