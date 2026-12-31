import unittest
from unittest.mock import patch

from earn.adapters.issuehunt import discover_issuehunt


class IssueHuntAdapterTests(unittest.TestCase):
    def test_uses_github_api_search_and_keeps_eligibility_unverified(self):
        issue = {
            "id": 123,
            "number": 7,
            "state": "open",
            "title": "IssueHunt bounty: fix parser $250",
            "body": "See IssueHunt for details.",
            "html_url": "https://github.com/acme/project/issues/7",
            "repository_url": "https://api.github.com/repos/acme/project",
            "labels": [{"name": "bounty"}],
            "assignees": [],
            "assignee": None,
            "updated_at": "2026-12-31T00:00:00Z",
        }
        seen = []

        def fake_fetch(url):
            seen.append(url)
            return {"items": [issue]}

        result = discover_issuehunt(fetch=fake_fetch)
        self.assertEqual(len(result), 1)
        self.assertIn("https://api.github.com/search/issues?", seen[0])
        self.assertEqual(result[0]["candidate_amount_usd"], 250.0)
        self.assertEqual(result[0]["funding_status"], "UNVERIFIED")
        self.assertEqual(result[0]["pakistan_eligibility"], "UNVERIFIED")
        self.assertEqual(result[0]["ai_permission"], "UNVERIFIED")

    def test_ignores_pull_requests_and_non_issuehunt_results(self):
        base = {
            "id": 1, "number": 1, "state": "open",
            "title": "Bounty $50", "body": "ordinary issue",
            "html_url": "https://github.com/acme/project/issues/1",
            "repository_url": "https://api.github.com/repos/acme/project",
            "labels": [], "assignees": [], "assignee": None,
        }
        pr = dict(base, id=2, pull_request={"url": "https://api.github.com"})
        result = discover_issuehunt(fetch=lambda _: {"items": [base, pr]})
        self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main()
