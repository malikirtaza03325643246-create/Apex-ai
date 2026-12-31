import unittest
from urllib.parse import parse_qs, urlparse

from adapters.algora import discover_algora


class AlgoraAdapterTests(unittest.TestCase):
    def issue(self, **overrides):
        row = {
            "id": 321,
            "number": 19,
            "state": "open",
            "title": "Algora bounty: fix parser $300",
            "body": "Please submit a tested fix.",
            "html_url": "https://github.com/acme/project/issues/19",
            "repository_url": "https://api.github.com/repos/acme/project",
            "labels": [{"name": "💎 Bounty"}],
            "assignees": [],
            "assignee": None,
            "updated_at": "2026-12-31T00:00:00Z",
        }
        row.update(overrides)
        return row

    def test_searches_github_bounty_label_and_keeps_money_unverified(self):
        seen = []

        def fake_fetch(url):
            seen.append(url)
            return {"items": [self.issue()]}

        rows = discover_algora(fetch=fake_fetch)
        self.assertEqual(len(rows), 1)
        self.assertIn("https://api.github.com/search/issues?", seen[0])
        query = parse_qs(urlparse(seen[0]).query)["q"][0]
        self.assertIn('label:"💎 Bounty"', query)
        self.assertEqual(rows[0]["candidate_amount_usd"], 300.0)
        self.assertEqual(rows[0]["funding_status"], "UNVERIFIED")
        self.assertEqual(rows[0]["pakistan_eligibility"], "UNVERIFIED")
        self.assertEqual(rows[0]["ai_permission"], "UNVERIFIED")
        self.assertEqual(rows[0]["execution_status"], "DISCOVERED_ONLY")

    def test_explicit_ai_prohibition_blocks_candidate(self):
        row = self.issue(body="AI-generated PRs are closed; human-only work.")
        result = discover_algora(fetch=lambda _: {"items": [row]})
        self.assertEqual(result[0]["ai_permission"], "BLOCKED")
        self.assertEqual(result[0]["execution_status"], "REJECTED_POLICY")

    def test_ignores_prs_non_bounty_labels_and_assigned_issues(self):
        ordinary = self.issue(labels=[{"name": "bug"}])
        pull = self.issue(id=322, pull_request={"url": "https://api.github.com"})
        assigned = self.issue(id=323, assignees=[{"login": "someone"}])
        result = discover_algora(fetch=lambda _: {"items": [ordinary, pull, assigned]})
        self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main()
