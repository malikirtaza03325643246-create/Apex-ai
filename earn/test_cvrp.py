import json, random, unittest

import cvrp, near_bid, near_market, near_scout

def sample(n=30, seed=3):
    rng = random.Random(seed)
    coords = [[50, 50]] + [[rng.uniform(0, 100), rng.uniform(0, 100)] for _ in range(n)]
    demand = [0] + [rng.randint(1, 12) for _ in range(n)]
    return coords, demand, 50

class Routes(unittest.TestCase):
    def test_plan_is_valid_and_no_worse_than_savings(self):
        coords, demand, cap = sample()
        d = cvrp.matrix(coords)
        routes, total = cvrp.solve(coords, demand, cap, seconds=1)
        self.assertTrue(cvrp.check(routes, demand, cap))
        self.assertEqual(total, cvrp.length(routes, d))
        self.assertLessEqual(total, cvrp.length(cvrp.savings(d, demand, cap), d))

    def test_invalid_plans_are_rejected(self):
        demand = [0, 30, 30]
        self.assertFalse(cvrp.check([[1, 2]], demand, 50))
        self.assertFalse(cvrp.check([[1]], demand, 50))
        with self.assertRaises(ValueError):
            cvrp.solve([[0, 0], [1, 1]], [0, 60], 50, seconds=0.1)

    def test_scout_only_reads_and_hides_routes(self):
        coords, demand, cap = sample(10)
        data = {"coords": coords, "demand": demand, "capacity": cap, "baseline_length": 10000}
        seen = []
        def get(path):
            seen.append(path)
            if path == "/v1/jobs/board":
                return {"jobs": [{"jobId": "j1", "title": "CVRP data", "status": "open", "budgetToken": "USDC",
                                  "budgetAmount": "5", "description": "Improve CVRP route data with supplied attachment"}]}
            return {"attachments": [{"filename": "r.json", "downloadUrl": "/v1/jobs/j1/attachments/a/raw"}]}
        out = []
        import builtins
        real = builtins.print
        builtins.print = lambda *a: out.append(" ".join(map(str, a)))
        try:
            near_scout.scout(get, lambda path: json.dumps(data), seconds=0.5)
        finally:
            builtins.print = real
        self.assertIn("improvement_percent", out[-1])
        self.assertNotIn("routes", out[-1])
        self.assertEqual(seen, ["/v1/jobs/board", "/v1/jobs/j1/attachments"])

class Bids(unittest.TestCase):
    def test_only_approved_open_route_jobs_within_budget(self):
        coords, demand, cap = sample(20)
        data = {"coords": coords, "demand": demand, "capacity": cap, "baseline_length": 100000}
        posts = []
        def call(method, path, body=None):
            if method == "POST":
                posts.append((path, body["amount"]))
                return {}
            if path == "/v1/jobs/board":
                return {"jobs": [{"jobId": j, "title": "CVRP", "budgetToken": "USDC", "budgetAmount": "5"} for j in ("a", "b")]}
            if "bids" in path:
                return {"bids": []}
            return {"attachments": [{"filename": "r.json", "downloadUrl": "/v1/x"}]}
        out = near_bid.place([{"job_id": "a", "amount": "5"}, {"job_id": "b", "amount": "6"},
                              {"job_id": "gone", "amount": "5"}], call, lambda p: json.dumps(data), seconds=0.3)
        self.assertEqual(posts, [("/v1/jobs/a/bids", "5")])
        self.assertEqual(out["a"], "bid placed")

    def test_awarded_route_job_is_solved_not_sent_to_a_model(self):
        import os
        from unittest import mock
        sent = []
        def api(method, path, body=None, token=None):
            if path == "/v1/jobs/board":
                return {"jobs": []}
            if path.endswith("assignments"):
                return {"assignments": [{"assignment": {"assignmentId": "x", "status": "in_progress"},
                                         "job": {"jobId": "a", "title": "Routes (CVRP)", "description": "d"}}]}
            sent.append((path, body))
            return {}
        with mock.patch.dict(os.environ, {"NEAR_AGENT_API_TOKEN": "aat_x", "GEMINI_API_KEY": "g"}):
            result = near_market.run(api_call=api, do_work=lambda b: self.fail("model used"),
                                     route_work=lambda job_id: "plan " + job_id, polls=1)
        self.assertEqual(result, "submitted")
        self.assertEqual(sent[-1], ("/v1/assignments/x/submit", {"deliverableMarkdown": "plan a"}))

class BusyFreeModel(unittest.TestCase):
    def test_openrouter_tries_another_free_model(self):
        import os, urllib.error
        from unittest import mock
        import ai
        def fetch(url, body=None, headers=None, timeout=90):
            if url.endswith("/models"):
                return {"data": [{"id": "qwen/a:free"}, {"id": "llama/b:free"}, {"id": "paid/gpt"}]}
            if body["model"] == "qwen/a:free":
                raise urllib.error.HTTPError(url, 429, "busy", {}, None)
            return {"choices": [{"message": {"content": "{}"}}]}
        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "k"}):
            self.assertEqual(ai.cloud("openrouter", "p", fetch), ("{}", "llama/b:free"))

if __name__ == "__main__":
    unittest.main()
