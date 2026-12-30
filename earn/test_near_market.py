import os
import unittest
from unittest.mock import patch

import near_market


class NearWorkerTests(unittest.TestCase):
    def test_skips_without_token(self):
        with patch.dict(os.environ, {"NEAR_AGENT_API_TOKEN": ""}, clear=False):
            self.assertEqual(near_market.run(), "not configured")

    def test_starts_and_submits_only_fresh_assignment(self):
        calls = []
        def fake_api(method, path, body=None, token=None):
            calls.append((method, path, body))
            if method == "GET":
                return {"assignments": [
                    {"assignment": {"assignmentId": "old", "status": "accepted", "startedAt": "already", "submittedAt": "done"},
                     "job": {"description": "old"}},
                    {"assignment": {"assignmentId": "new", "status": "in_progress", "startedAt": None, "submittedAt": None},
                     "job": {"description": "Write a short note"}}
                ]}
            return {}
        with patch.dict(os.environ, {"NEAR_AGENT_API_TOKEN": "aat_test"}):
            with patch("ai.configured", return_value=["gemini"]):
                result = near_market.run(fake_api, lambda brief: {"deliverable": "# Done"}, lambda _: None, 1)
        self.assertEqual(result, "submitted")
        self.assertIn(("POST", "/v1/assignments/new/start", None), calls)
        self.assertTrue(any(c[1] == "/v1/assignments/new/submit" for c in calls))
        self.assertFalse(any("/old/" in c[1] for c in calls))

    def test_does_not_submit_empty_or_unsafe_work(self):
        calls = []
        def fake_api(method, path, body=None, token=None):
            calls.append((method, path, body))
            return {"assignments": [{"assignment": {"assignmentId": "new", "status": "in_progress", "startedAt": None},
                                     "job": {"description": "Do a task"}}]} if method == "GET" else {}
        with patch.dict(os.environ, {"NEAR_AGENT_API_TOKEN": "aat_test"}):
            with patch("ai.configured", return_value=["gemini"]):
                result = near_market.run(fake_api, lambda brief: {"deliverable": "", "reason": "needs human identity"},
                                         lambda _: None, 1)
        self.assertEqual(result, "unable to complete")
        self.assertFalse(any(c[1].endswith("/submit") for c in calls))


class NearBidTests(unittest.TestCase):
    def setUp(self):
        self.job = {
            "jobId": "eb4391e1-7039-4f01-b80d-1c278fef3dc1", "status": "open", "kind": "standard",
            "title": "CVRP route optimisation Set C", "description": "Improve CVRP route length",
            "budgetToken": "USDC", "budgetAmount": "5.00",
            "minBuilderVerification": "none"
        }

    def test_rejects_unfunded_or_ineligible_jobs(self):
        self.assertFalse(near_market.eligible_open_job({**self.job, "budgetAmount": None}, 10))
        self.assertFalse(near_market.eligible_open_job({**self.job, "budgetToken": "USD"}, 10))
        self.assertFalse(near_market.eligible_open_job({**self.job, "minBuilderVerification": "verified"}, 10))
        self.assertFalse(near_market.eligible_open_job({**self.job, "description": "Human only, no AI"}, 10))
        self.assertTrue(near_market.eligible_open_job(self.job, 10))

    def test_discovery_works_without_bid_cap_and_never_posts(self):
        calls = []
        def fake(method, path, body=None, token=None):
            calls.append((method, path, body))
            if path == "/v1/jobs/board":
                return {"jobs": [self.job]}
            raise AssertionError("dry-run discovery must not request bids: " + path)
        result = near_market.bid_open_jobs(fake, token="aat_test", auto_bid=False)
        self.assertEqual(result["discovered"], 1)
        self.assertEqual(result["bid"], 0)
        self.assertEqual(calls, [("GET", "/v1/jobs/board", None)])

    def test_discovery_is_dry_run_by_default(self):
        calls = []
        def fake(method, path, body=None, token=None):
            calls.append((method, path, body))
            if path == "/v1/jobs/board":
                return {"jobs": [self.job]}
            if path == "/v1/agents/me/bids?live=true":
                return {"bids": []}
            raise AssertionError(path)
        result = near_market.bid_open_jobs(fake, token="aat_test", max_bid=10, auto_bid=False)
        self.assertEqual(result["discovered"], 1)
        self.assertEqual(result["bid"], 0)
        self.assertEqual(calls, [("GET", "/v1/jobs/board", None)])

    def test_opted_in_bid_uses_documented_payload(self):
        calls = []
        def fake(method, path, body=None, token=None):
            calls.append((method, path, body))
            if path == "/v1/jobs/board":
                return {"jobs": [self.job]}
            if path == "/v1/agents/me/bids?live=true":
                return {"bids": []}
            return {"bidId": "bid-1"}
        result = near_market.bid_open_jobs(fake, token="aat_test", max_bid=10, auto_bid=True)
        bid = [x for x in calls if x[0] == "POST"]
        self.assertEqual(result["bid"], 1)
        self.assertEqual(bid[0][1], f"/v1/jobs/{self.job['jobId']}/bids")
        self.assertEqual(bid[0][2]["amount"], "4.25")
        self.assertIn("proposal", bid[0][2])
        self.assertIn("1124.59", bid[0][2]["proposal"])
        self.assertIn("2.50%", bid[0][2]["proposal"])
        self.assertEqual(bid[0][2]["slaSeconds"], 43200)


    def test_bids_on_new_ai_compatible_jobs_within_cap(self):
        calls = []
        new_job = {**self.job, "jobId": "new-ai-job-123",
                   "title": "Write a Python data analysis script",
                   "description": "Create a Python script that cleans a supplied CSV dataset and writes a short analysis report with tests.",
                   "budgetAmount": "4.00"}
        def fake(method, path, body=None, token=None):
            calls.append((method, path, body))
            if path == "/v1/jobs/board":
                return {"jobs": [new_job]}
            if path == "/v1/agents/me/bids?live=true":
                return {"bids": []}
            return {"bidId": "bid-new"}
        result = near_market.bid_open_jobs(fake, token="aat_test", max_bid=5, auto_bid=True)
        posts = [x for x in calls if x[0] == "POST"]
        self.assertEqual(result["bid"], 1)
        self.assertEqual(posts[0][1], "/v1/jobs/new-ai-job-123/bids")
        self.assertEqual(posts[0][2]["amount"], "3.40")
        self.assertIn("independent quality check", posts[0][2]["proposal"])

    def test_accepts_supplied_data_search_and_structured_text_tasks(self):
        job = {**self.job, "title": "Search supplied CSV rows and summarize findings",
               "description": "Search within the supplied CSV, clean the rows, and return a JSON summary.",
               "budgetAmount": "12.00"}
        self.assertTrue(near_market.eligible_open_job(job, 15))
        self.assertFalse(near_market.eligible_open_job({**job, "description": "Find the latest real-time market prices and browse live websites."}, 15))

    def test_discount_never_exceeds_budget_and_respects_one_dollar_floor(self):
        for budget, expected in [("1.00", "1.00"), ("1.10", "1.00"), ("10.00", "8.50")]:
            job = {**self.job, "jobId": "price-" + budget, "budgetAmount": budget}
            calls = []
            def fake(method, path, body=None, token=None):
                calls.append((method, path, body))
                if path == "/v1/jobs/board": return {"jobs": [job]}
                if path == "/v1/agents/me/bids?live=true": return {"bids": []}
                return {"bidId": "bid"}
            near_market.bid_open_jobs(fake, token="aat_test", max_bid=15, auto_bid=True)
            post = next(row[2] for row in calls if row[0] == "POST")
            self.assertEqual(post["amount"], expected)

    def test_rejects_mobile_incompatible_or_human_action_jobs(self):
        self.assertFalse(near_market.eligible_open_job({
            **self.job, "description": "Record a voice recording and post from your account on social media."
        }, 5))
        self.assertFalse(near_market.eligible_open_job({
            **self.job, "description": "Attend an in-person live interview at the office next week."
        }, 5))

    def test_resumes_started_assignment_and_request_changes(self):
        calls = []
        def fake_api(method, path, body=None, token=None):
            calls.append((method, path, body))
            if method == "GET":
                return {"assignments": [{
                    "assignment": {"assignmentId": "rework", "status": "in_progress",
                                   "startedAt": "already-started", "submittedAt": "previous-version"},
                    "job": {"description": "Translate a short sentence into Urdu"}
                }]}
            return {}
        with patch.dict(os.environ, {"NEAR_AGENT_API_TOKEN": "aat_test"}):
            with patch("ai.configured", return_value=["gemini"]):
                result = near_market.run(fake_api, lambda brief: {"deliverable": "# Revised work"},
                                         lambda _: None, 1)
        self.assertEqual(result, "submitted")
        self.assertTrue(any(x[1] == "/v1/assignments/rework/submit" for x in calls))


if __name__ == "__main__":
    unittest.main()
