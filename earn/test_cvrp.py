import json, random, unittest

import cvrp, near_scout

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
                                  "budgetAmount": "5", "description": "api"}]}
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

if __name__ == "__main__":
    unittest.main()
