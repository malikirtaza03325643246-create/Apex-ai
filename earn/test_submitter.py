"""Tests for the external GitHub PR submitter."""
import unittest
import submitter

class SubmitterTests(unittest.TestCase):
    def test_missing_token_blocks_without_api_calls(self):
        def fail(*args, **kwargs): self.fail("API must not be called")
        got = submitter.submit_pull_request(repository="owner/repo",
            issue_url="https://github.com/owner/repo/issues/1", title="Fix", body="solution",
            files={"src/fix.py": "print(1)"}, token="", request=fail)
        self.assertEqual(got["status"], "BLOCKED")
        self.assertIn("EXTERNAL_GITHUB_TOKEN", got["reason"])

    def test_invalid_path_blocks(self):
        got = submitter.submit_pull_request(repository="owner/repo",
            issue_url="https://github.com/owner/repo/issues/1", title="Fix", body="solution",
            files={"../oops.py": "print(1)"}, token="secret", request=lambda *a: {})
        self.assertEqual(got["status"], "BLOCKED")

    def test_creates_branch_files_and_pr(self):
        calls = []
        def fake(method, url, token, payload=None):
            calls.append((method, url, payload))
            if method == "GET" and url.endswith("/git/ref/heads/main"):
                return {"object": {"sha": "abcdef1234567890"}}
            if method == "POST" and url.endswith("/pulls"):
                return {"html_url": "https://github.com/owner/repo/pull/9"}
            return {}
        got = submitter.submit_pull_request(repository="owner/repo",
            issue_url="https://github.com/owner/repo/issues/1", title="Fix parser", body="tested",
            files={"src/fix.py": "print(1)"}, base="main", token="token", request=fake)
        self.assertEqual(got["status"], "SUBMITTED")
        self.assertEqual(got["pr_url"], "https://github.com/owner/repo/pull/9")
        self.assertTrue(any(x[0] == "POST" and x[1].endswith("/git/refs") for x in calls))
        self.assertTrue(any(x[0] == "PUT" and "/contents/src/fix.py" in x[1] for x in calls))
        self.assertTrue(any(x[0] == "POST" and x[1].endswith("/pulls") for x in calls))

if __name__ == "__main__":
    unittest.main()
