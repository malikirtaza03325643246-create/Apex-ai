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
                    {"assignment": {"assignmentId": "old", "startedAt": "already", "submittedAt": None},
                     "job": {"description": "old"}},
                    {"assignment": {"assignmentId": "new", "startedAt": None, "submittedAt": None},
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
            return {"assignments": [{"assignment": {"assignmentId": "new", "startedAt": None},
                                     "job": {"description": "Do a task"}}]} if method == "GET" else {}
        with patch.dict(os.environ, {"NEAR_AGENT_API_TOKEN": "aat_test"}):
            with patch("ai.configured", return_value=["gemini"]):
                result = near_market.run(fake_api, lambda brief: {"deliverable": "", "reason": "needs human identity"},
                                         lambda _: None, 1)
        self.assertEqual(result, "unable to complete")
        self.assertFalse(any(c[1].endswith("/submit") for c in calls))


if __name__ == "__main__":
    unittest.main()
