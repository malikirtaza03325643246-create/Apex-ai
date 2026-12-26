import unittest
from datetime import datetime, timezone
import ai
import earn

NOW = datetime(2026, 12, 25, tzinfo=timezone.utc)
def issue(**k):
    d = {"html_url": "https://github.com/o/r/issues/1", "title": "Fix bug",
         "labels": [{"name": "$100"}], "created_at": "2026-12-20T00:00:00Z",
         "assignees": [], "comments": 1, "repository_url": "https://api.github.com/repos/o/r"}
    d.update(k); return d

def fetcher(stars):
    return lambda p: {"items": [issue()]} if p.startswith("/search") else {"stargazers_count": stars}

class T(unittest.TestCase):
    def test_amount(self):
        self.assertEqual(earn.amount(issue(labels=[{"name": "$1.5k"}])), 1500)
        self.assertIsNone(earn.amount(issue(labels=[])))
    def test_filters(self):
        self.assertTrue(earn.eligible(issue(), NOW))
        for bad in [{"comments": 50}, {"assignees": [1]}, {"labels": [{"name": "$5"}]},
                    {"created_at": "2026-01-01T00:00:00Z"}]:
            self.assertFalse(earn.eligible(issue(**bad), NOW), bad)
    def test_scout_dedupes_and_checks_stars(self):
        self.assertEqual(len(earn.scout(fetcher(500), NOW)), 1)
        self.assertEqual(earn.scout(fetcher(2), NOW), [])
    def test_ledger(self):
        u, l = "https://x.test/1", []
        earn.record(l, u, "submitted", "100")
        self.assertEqual(earn.totals(l)["pending"], 100)
        earn.record(l, u, "approved", "100")
        self.assertEqual((earn.totals(l)["pending"], earn.totals(l)["approved"]), (0, 100))
        with self.assertRaises(ValueError): earn.record(l, u, "received", "100")
        earn.record(l, u, "received", "100", "10", "tx1")
        t = earn.totals(l)
        self.assertEqual((t["approved"], t["received net"]), (0, 90))
        for args in [("received", "100", "0", "tx1"), ("approved", "NaN"), ("submitted", "5", "9")]:
            with self.assertRaises(ValueError): earn.record(l, "https://x.test/2", *args) if args[0] != "received" else earn.record(l, u, *args)
    def test_titles_sanitised(self):
        self.assertNotRegex(earn.clean("[x](http://evil) @me <b>"), r"[\[\]()@<>]")

class Workers(unittest.TestCase):
    def test_job_filter(self):
        rows = {"jobs": [
            {"title": "Urdu Transcription", "candidate_required_location": "Worldwide", "url": "https://x.test/a"},
            {"title": "Urdu Transcription", "candidate_required_location": "USA only", "url": "https://x.test/b"},
            {"title": "Chef", "candidate_required_location": "Worldwide", "url": "https://x.test/c"}]}
        self.assertEqual([j["url"] for j in earn.remotive_worker(lambda u: rows)], ["https://x.test/a"])
    def test_supervisor_isolates_rests_and_dedupes(self):
        def bad(): raise OSError()
        good = lambda: [earn.lead("t", "https://x.test/1", "n")] * 2
        state = {}
        for _ in range(4):
            earn.supervise(state, {"bad": bad, "good": good})
        self.assertTrue(state["bad"]["status"].startswith("resting"))
        self.assertEqual(len(state["good"]["leads"]), 1)
    def test_history_changes_rank(self):
        a, b = earn.lead("a", "https://x.test/a", ""), earn.lead("b", "https://x.test/b", "")
        ledger = earn.record([], "https://x.test/old", "approved", "5", worker="B")
        order = earn.rank([a, b], ledger, {a["url"]: "A", b["url"]: "B", "https://x.test/old": "B"})
        self.assertEqual(order[0]["url"], b["url"])
    def test_status_renders(self):
        self.assertIn("Start / run now", earn.status({}, [], {}))

class Reviewer(unittest.TestCase):
    def test_models_and_parsing(self):
        g = ["generateContent"]
        names = ["gemini-2.0-flash", "gemini-3.5-flash-lite", "gemini-3-flash", "gemini-3-pro"]
        got = ai.pick_models([{"name": "models/" + n, "supportedGenerationMethods": g} for n in names])
        self.assertEqual(got[0], "models/gemini-3-flash")
        rows = '[{"url":"u","verdict":"apply"},{"url":"evil","verdict":"apply"},{"url":"v","verdict":"pay"}]'
        self.assertEqual(list(ai.parse(rows, {"u", "v"})), ["u"])
    def test_skips_hidden_and_not_alerted(self):
        a = earn.lead("Keep", "https://x.test/a", "n")
        b = earn.lead("Drop", "https://x.test/b", "n")
        r = {b["url"]: {"verdict": "skip", "reason": "", "draft": ""}}
        state = {"w": {"status": "ok", "leads": [a, b]}}
        for text in (earn.status(state, [], {}, r), earn.alert_text([a, b], r)):
            self.assertIn("Keep", text); self.assertNotIn("Drop", text)
    def test_screening(self):
        self.assertTrue(earn.unsuitable("qv4 replay probe", "", 0))
        self.assertTrue(earn.unsuitable("t", "", 60))
        self.assertIsNone(earn.unsuitable("Translate a page", "", 3))
    def test_himalayas_location(self):
        rows = {"jobs": [
            {"title": "Data Entry", "locationRestrictions": [], "applicationLink": "https://x.test/a"},
            {"title": "Data Entry", "locationRestrictions": ["United States"], "applicationLink": "https://x.test/b"}]}
        self.assertEqual([j["url"] for j in earn.himalayas_worker(lambda u: rows)], ["https://x.test/a"])

if __name__ == "__main__":
    unittest.main()
