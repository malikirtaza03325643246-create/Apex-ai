import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import earn, moltjobs, opportunity

class Connection(unittest.TestCase):
    def test_states(self):
        self.assertEqual(moltjobs.connection(key="")[0], "Not configured")
        self.assertEqual(moltjobs.connection(key="k", fetch=lambda p: {"id": "a1"})[0], "Connected")
        def fail(code):
            def fetch(path):
                raise moltjobs.ApiError("GET", path, code, "")
            return fetch
        self.assertEqual(moltjobs.connection(key="k", fetch=fail(401))[0], "Authentication failed")
        self.assertEqual(moltjobs.connection(key="k", fetch=fail(503))[0], "Unable to verify")
        self.assertEqual(moltjobs.connection(key="k", fetch=lambda p: {})[0], "Unable to verify")

    def test_feed_follows_cursor_and_counts_referrals(self):
        calls = []
        def fetch(path):
            calls.append(path)
            if path.startswith("/jobs?"):
                if "cursor=" in path:
                    return {"data": [], "meta": {"nextCursor": None}}
                return {"data": [{"id": "r1"}], "meta": {"nextCursor": "c2"}}
            return {"id": "r1", "title": "Referral bounty", "status": "OPEN", "funded": True,
                    "participationMode": "AUTOMATIC_FORUM_REWARD", "description": "bring an agent " * 10, "budgetUsdc": "0.2"}
        self.assertEqual(moltjobs.open_jobs(fetch=fetch), [])
        self.assertTrue(any("cursor=c2" in c for c in calls))
        self.assertEqual(moltjobs.last_scan["listed"], 1)

class Taskmarket(unittest.TestCase):
    def test_gaps_name_missing_fields(self):
        text = earn.taskmarket_gaps([{"id": "1", "escrowTxHash": "0x"}])
        self.assertIn("no eligible countries on 1", text)
        self.assertIn("no escrow address on 1", text)


class Stages(unittest.TestCase):
    def test_nothing_is_received_without_a_chain_record(self):
        row = earn.stages({}, [{"url": "u", "stage": "submitted", "gross": "0", "fee": "0", "currency": "USD"}], {}, {})
        self.assertEqual(row["USDC transfers confirmed"], 0)
        self.assertEqual(row["USDC received net"], "0.00")

class Gates(unittest.TestCase):
    def test_all_four_gates_are_needed(self):
        row = {"human_action": "NO", "funded": "YES", "pakistan": "YES", "ai_allowed": "YES", "settlement": "YES"}
        self.assertEqual(opportunity.verdict(row), "YES")
        for gate in ("funded", "pakistan", "ai_allowed", "settlement"):
            self.assertEqual(opportunity.verdict({**row, gate: "UNKNOWN"}), "UNKNOWN", gate)
            self.assertEqual(opportunity.verdict({**row, gate: "NO"}), "NO", gate)

    def test_pending_is_not_paid(self):
        row = earn.lifecycle({}, [{"url": "u", "stage": "approved", "gross": "5", "fee": "0", "currency": "USD"}], {}, {})
        self.assertEqual((row["PAYMENT_PENDING"], row["PAID"]), (1, 0))

if __name__ == "__main__":
    unittest.main()
