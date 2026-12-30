import io, json, os, unittest, urllib.error
from unittest import mock

import earn, moltjobs, near_market

class MoltJobs(unittest.TestCase):
    def test_referral_rewards_are_never_bid_on(self):
        row = {"id": "r", "title": "Referral bounty #1", "status": "OPEN", "funded": True, "budgetUsdc": "0.2",
               "inputData": {"generalDescription": "Reward is automatic for forum participation. No bid is needed."}}
        self.assertEqual(moltjobs.open_jobs(fetch=lambda path: [row] if "?" in path else row), [])

    def test_reads_retry_but_posts_do_not_and_errors_name_the_call(self):
        calls = []
        def opener(req, timeout):
            calls.append(req)
            raise urllib.error.HTTPError(req.full_url, 503, "x", {},
                                         io.BytesIO(json.dumps({"detail": "down", "requestId": "abc"}).encode()))
        with self.assertRaises(moltjobs.ApiError) as ctx:
            moltjobs.request("GET", "/jobs?x=1", key="secretkey", opener=opener, sleep=lambda s: None)
        self.assertEqual(len(calls), 3)
        self.assertEqual(str(ctx.exception), "GET /jobs: HTTP 503 down abc")
        self.assertEqual(calls[0].get_header("X-api-key"), "secretkey")
        calls.clear()
        with self.assertRaises(moltjobs.ApiError):
            moltjobs.request("POST", "/jobs/1/bids", {}, "secretkey", opener=opener, sleep=lambda s: None)
        self.assertEqual(len(calls), 1)

class MoltSteps(unittest.TestCase):
    def test_a_delivery_error_is_not_reported_as_a_bidding_error(self):
        class Fake:
            bid_open_jobs = staticmethod(lambda: "ok: 0 bids placed")
            verified_paid_jobs = staticmethod(lambda: [])
            @staticmethod
            def execute_assigned():
                raise moltjobs.ApiError("GET", "/agents/1/jobs?x", 500, "boom")
        health = {}
        with mock.patch.dict(os.environ, {"APEX_MOLTJOBS_PAKISTAN_VERIFIED": "true"}):
            with mock.patch.object(earn, "save"):
                earn.run_moltjobs(health, [], Fake)
        self.assertEqual(health["moltjobs_bids"], "ok: 0 bids placed")
        self.assertEqual(health["moltjobs_deliveries"], "failed: GET /agents/1/jobs: HTTP 500 boom")

class Near(unittest.TestCase):
    def job(self, title, description, amount="5"):
        return {"status": "open", "budgetToken": "USDC", "budgetAmount": amount, "title": title,
                "description": description}

    def test_live_data_and_tiny_jobs_are_not_bid_on(self):
        for title, text in (("Fetch Senate Election Results and Map", "Return the results data as a report"),
                            ("Search and identify top NEAR AI agent marketplaces", "Research report please")):
            self.assertFalse(near_market.eligible_open_job(self.job(title, text)))
        self.assertFalse(near_market.eligible_open_job(self.job("Summary", "Write a 200 word summary", "0.01")))
        self.assertTrue(near_market.eligible_open_job(self.job("Routes (CVRP)", "Our current plan is a route baseline")))

    def test_award_needing_live_data_is_declined_not_invented(self):
        sent = []
        def api(method, path, body=None, token=None):
            if path == "/v1/jobs/board":
                return {"jobs": []}
            if path.endswith("assignments"):
                return {"assignments": [{"assignment": {"assignmentId": "a1", "status": "in_progress"},
                        "job": {"jobId": "j1", "title": "Gather marketplace data", "description": "gather it"}}]}
            sent.append(path)
            return {}
        with mock.patch.dict(os.environ, {"NEAR_AGENT_API_TOKEN": "aat_x", "GEMINI_API_KEY": "g"}):
            out = near_market.run(api_call=api, do_work=lambda b: self.fail("model used"), route_work=lambda j: "", polls=1)
        self.assertEqual((out, sent), ("declined", ["/v1/assignments/a1/decline"]))

    def test_bid_status_is_counted(self):
        api = lambda method, path, body=None, token=None: {"bids": [{"status": "pending"}, {"status": "pending"}]}
        self.assertEqual(near_market.bid_status(api, "aat_x"), "2 pending")

class Pause(unittest.TestCase):
    def test_pause_stops_bids_and_submissions(self):
        sent = []
        def api(method, path, body=None, token=None):
            if method == "POST":
                sent.append(path)
            if path == "/v1/jobs/board":
                return {"jobs": [{"jobId": "j", "status": "open", "budgetToken": "USDC", "budgetAmount": "5",
                                  "title": "Write an article", "description": "A writing task with enough detail"}]}
            return {}
        with mock.patch.object(near_market, "paused", lambda: True), \
             mock.patch.dict(os.environ, {"NEAR_AGENT_API_TOKEN": "aat_x"}):
            near_market.bid_open_jobs(api_call=api, max_bid=5, auto_bid=True)
            self.assertEqual(near_market.run(api_call=api, polls=1), "paused")
        self.assertEqual(sent, [])

class BidRecords(unittest.TestCase):
    def test_ids_and_amounts_without_messages(self):
        api = lambda m, p, b=None, token=None: {"bids": [{"bidId": "b1", "amount": "5", "status": "pending",
                                                        "message": "private", "job": {"jobId": "j", "title": "T"}}]}
        row = near_market.bid_records(api, "aat_x")[0]
        self.assertEqual((row["bid_id"], row["amount"], row["status"]), ("b1", "5", "pending"))
        self.assertNotIn("private", json.dumps(row))

class Gates(unittest.TestCase):
    def test_hard_blocks_and_ordinary_work(self):
        import gates
        for text in ("Send a deposit to start", "Staking required", "Complete KYC first", "Join a phone call",
                     "Post it from your own X account", "No AI please, human-only", "Share your private key",
                     "Retweet this post", "Join our Discord invite", "Record a video", "Ship a physical package"):
            self.assertIsNotNone(gates.blocked(text), text)
        for text in ("Write a Python parser with tests", "Translate this article into Urdu",
                     "Build a signature block for an email template", "Research staff onboarding"):
            self.assertIsNone(gates.blocked(text), text)

class Opportunities(unittest.TestCase):
    def test_unknown_is_never_yes_and_duplicates_collapse(self):
        import opportunity
        item = {"title": "Write parser", "url": "https://a.example/1", "task": "Write a parser", "usd": 5}
        self.assertEqual(opportunity.build("GitHub bounties", item)["eligible"], "UNKNOWN")
        self.assertEqual(opportunity.build("MoltJobs funded jobs", item)["eligible"], "UNKNOWN")  # country not documented
        self.assertEqual(opportunity.build("near", item)["eligible"], "NO")  # NEAR is outside Base-USDC-only policy
        self.assertEqual(opportunity.build("near", dict(item, task="Complete KYC"))["eligible"], "NO")
        state = {"A": {"leads": [item]}, "B": {"leads": [dict(item)]}}
        self.assertEqual(len(opportunity.collect(state, lambda u: u)), 1)

class Awards(unittest.TestCase):
    def test_new_award_change_and_deadline_alert_once(self):
        from datetime import datetime, timezone
        now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        row = {"id": "a", "title": "Routes", "status": "in_progress", "deadline": "2026-12-30T15:00:00Z", "submitted_at": ""}
        known = {}
        first = earn.award_alerts(known, [row], now)
        self.assertEqual(len(first), 2)
        self.assertEqual(earn.award_alerts(known, [row], now), [])
        self.assertIn("-> accepted", earn.award_alerts(known, [dict(row, status="accepted", submitted_at="x")], now)[0])

    def test_submission_is_read_back(self):
        calls = []
        def call(method, path, body=None):
            calls.append(method)
            return {"assignments": [{"assignment": {"assignmentId": "a", "submittedAt": "T"}}]}
        self.assertIn("confirmed", near_market.submit(call, "a", "work"))
        self.assertIn("UNCONFIRMED", near_market.submit(call, "b", "work"))
        self.assertEqual(calls, ["POST", "GET", "POST", "GET"])

class Opire(unittest.TestCase):
    def test_only_open_unclaimed_bounties(self):
        row = {"url": "https://github.com/o/r/issues/1", "title": "Fix", "pendingPrice": {"unit": "USD_CENT", "value": 5000}}
        rows = [row, dict(row, claimerUsers=[1], url="https://github.com/o/r/issues/2")]
        out = earn.opire_worker(lambda url: rows, lambda path: {"state": "open"})
        self.assertEqual([x["url"] for x in out], [row["url"]])

if __name__ == "__main__":
    unittest.main()
