# Refresh scan trigger: keep opportunity discovery running after Worker release.
"""Apex earn supervisor: discovers and screens opportunities, drafts general deliverables,
submits only through explicitly supported marketplace integrations, and verifies receipts.
It never signs up for accounts, signs wallet transactions, or transfers funds."""
import hashlib, json, os, re, sys, urllib.parse, urllib.request
import gates
import money
import opportunity
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
sys.path[:0] = [str(ROOT.parent), str(ROOT.parent / "scripts")]  # reuse existing scouts
QUERIES = ['label:"💎 Bounty" state:open type:issue no:assignee',
           'label:bounty state:open type:issue no:assignee']
MIN_USD, MAX_USD, MAX_COMMENTS, MAX_AGE_DAYS, MIN_STARS, QUEUE_CAP = 25, 5000, 8, 60, 50, 10
STAGES = ["applied", "accepted", "completed", "submitted", "rejected", "approved", "received"]
RISK = re.compile(r"seed phrase|private key|recovery phrase|mint(ing)? fee|activation fee|"
                  r"unlimited approv|deposit (required|first|to (claim|join|unlock))|"
                  r"\b(stake|pay|send)\b.{0,30}?\bto (claim|join|unlock|receive)", re.I)

def api(path):
    req = urllib.request.Request("https://api.github.com" + path, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "apex-earn"})
    if os.getenv("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def amount(issue):
    """USD figure from labels or title only; bodies are too unreliable."""
    text = " ".join([l["name"] for l in issue.get("labels", [])] + [issue.get("title", "")])
    found = re.findall(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s?([kK]\b)?", text)
    values = [float(n.replace(",", "")) * (1000 if k else 1) for n, k in found]
    return min(values) if values else None

def eligible(issue, now):
    usd = amount(issue)
    created = datetime.fromisoformat(issue["created_at"].replace("Z", "+00:00"))
    return (usd is not None and MIN_USD <= usd <= MAX_USD
            and not issue.get("assignees") and "pull_request" not in issue
            and issue.get("comments", 0) <= MAX_COMMENTS
            and now - created <= timedelta(days=MAX_AGE_DAYS))

def scout(fetch=api, now=None):
    now = now or datetime.now(timezone.utc)
    seen, stars, out = set(), {}, []
    for q in QUERIES:
        res = fetch("/search/issues?per_page=50&sort=created&q=" + urllib.parse.quote(q))
        print(f"GitHub search: fetched {len(res['items'])}, pass basic filters "
              f"{sum(eligible(i, now) for i in res['items'])}")
        for i in res["items"]:
            url = i["html_url"]
            if url in seen or not eligible(i, now):
                continue
            seen.add(url)
            repo = i["repository_url"].split("/repos/")[1]
            if repo not in stars:
                if len(stars) >= 25:  # stay well inside rate limits
                    continue
                stars[repo] = fetch("/repos/" + repo)["stargazers_count"]
            if stars[repo] >= MIN_STARS:
                out.append({"url": url, "title": i["title"], "usd": amount(i),
                            "repo": repo, "comments": i["comments"]})
    out.sort(key=lambda x: (x["comments"], -x["usd"]))
    return out

# ---- workers: each returns a list of leads; the supervisor isolates failures ----
ROLE = re.compile(
    r"annotat|label(l)?er|transcri|translat|proofread|copyedit|copywriter|\beditor\b|"
    r"content moderat|community moderat|customer support|support specialist|urdu|punjabi|hindi|"
    r"data (entry|label|collect|analyst)|ai (train|tutor)|prompt evaluat|evaluator|\brater\b|"
    r"virtual assistant|research assistant|qa analyst|quality assurance|python|automation", re.I
)
PLACE = re.compile(r"worldwide|anywhere|global|pakistan|\basia\b", re.I)
RSS_EXCLUDED_PLACE = re.compile(
    r"(?:only applicants in|applicants must be based in|must be located in|location restricted to)\s+"
    r"(?:the\s+)?(?:United States|U\.?S\.?A?\.?|Canada|United Kingdom|UK|India|Australia)\b", re.I
)

def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "apex-earn (GitHub Actions)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def lead(title, url, note, comments=0, usd=None):
    return {"title": str(title), "url": str(url), "note": note, "comments": comments, "usd": usd}

def bounty_worker():
    return [lead(x["title"], x["url"], x["repo"], x["comments"], x["usd"]) for x in scout()]

def jobs(rows, title, place, url, source):
    print(f"{source}: fetched {len(rows)}, title matches "
          f"{sum(bool(ROLE.search(str(j.get(title, '')))) for j in rows)}")
    return [lead(j[title], j[url], f"{source}, {j[place]}") for j in rows
            if j.get(title) and str(j.get(url, "")).startswith("https://")
            and ROLE.search(j[title]) and PLACE.search(str(j.get(place, "")))]

def remotive_worker(fetch=get_json):
    return jobs(fetch("https://remotive.com/api/remote-jobs")["jobs"],
                "title", "candidate_required_location", "url", "via Remotive")

def remoteok_worker(fetch=get_json):
    return jobs(fetch("https://remoteok.com/api")[1:], "position", "location", "url", "via Remote OK")

def jobicy_worker(fetch=get_json):
    return jobs(fetch("https://jobicy.com/api/v2/remote-jobs?count=100")["jobs"],
                "jobTitle", "jobGeo", "url", "via Jobicy")

def himalayas_worker(fetch=get_json):
    rows, cursor = [], None
    for _ in range(5):
        page = fetch("https://himalayas.app/jobs/api?limit=20" +
                     (f"&cursor={urllib.parse.quote(cursor)}" if cursor else ""))
        rows += page["jobs"]
        cursor = page.get("nextCursor")
        if not cursor:
            break
    for j in rows:  # an empty restriction list means open everywhere
        j["place"] = ", ".join(j.get("locationRestrictions") or []) or "Worldwide"
    return jobs(rows, "title", "place", "applicationLink", "via Himalayas")

TASKMARKET_AI_BLOCK = re.compile(
    r"\b(no ai|no artificial intelligence|do not use ai|don't use ai|"
    r"human[- ]only|must be completed by a human|no automated agents|"
    r"no bots|no automation)\b", re.I
)
TASKMARKET_NON_PAKISTAN = re.compile(
    r"(?:only|must)\s+(?:workers?\s+)?(?:be\s+)?(?:based|located|resident)\s+in\s+"
    r"(?:the\s+)?(?:united states|usa|u\.s\.?|canada|united kingdom|uk|india|australia)\b", re.I
)

def unsuitable(title, text, entries):
    """Reason to drop a Taskmarket listing, or None."""
    low = (title + " " + text).lower()
    if "replay probe" in low:
        return "test listing"
    if "first-timers only" in low and "treasury" in low:
        return "needs a new wallet and on-chain audit"
    if TASKMARKET_AI_BLOCK.search(low):
        return "task explicitly prohibits AI/automation or requires human-only work"
    if TASKMARKET_NON_PAKISTAN.search(low):
        return "explicit location restriction excludes Pakistan"
    if entries >= 50:
        return "50+ entries: crowded"
    return None

def taskmarket_reward_usdc(value):
    """Taskmarket REST rewards are six-decimal base-unit strings (USDC on Base)."""
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    if not amount.is_finite() or amount <= 0:
        return None
    return amount / Decimal("1000000")


def taskmarket_candidates(tasks, now=None):
    """Use Taskmarket's documented TaskResponse fields; unknown AI/country terms stay excluded."""
    now = now or datetime.now(timezone.utc)
    out = []
    for task in tasks:
        if not isinstance(task, dict):
            continue
        task_id = str(task.get("id") or "").strip()
        description = str(task.get("description") or "").strip()
        if not task_id or not description:
            continue
        if str(task.get("status") or "").lower() != "open":
            continue
        if str(task.get("mode") or "").lower() != "bounty":
            continue
        if str(task.get("taskVisibility") or "public").lower() != "public":
            continue
        chain = task.get("chainId")
        if str(chain) != "8453":
            continue

        # Taskmarket documents reward as the gross amount held in escrow,
        # in six-decimal base units. Base's payment token is USDC.
        reward = taskmarket_reward_usdc(task.get("reward"))
        if reward is None:
            continue

        expiry = str(task.get("expiryTime") or "")
        if not expiry:
            continue
        try:
            if datetime.fromisoformat(expiry.replace("Z", "+00:00")) <= now:
                continue
        except ValueError:
            continue
        if task.get("submissionWindowOpen") is False:
            continue

        # Actual TaskResponse worker-requirement fields. Apex has no configured
        # identity attestation or country-specific credential.
        if task.get("identity") or task.get("verifiedBy"):
            continue

        terms = " ".join((description, " ".join(map(str, task.get("tags") or []))))
        if gates.blocked(terms):
            continue
        if TASKMARKET_AI_BLOCK.search(terms) or TASKMARKET_NON_PAKISTAN.search(terms):
            continue
        # Taskmarket's public Base bounty feed is open to agents by platform design.
        # Its TaskResponse has no country-eligibility field: absent an explicit
        # location exclusion, public tasks remain globally accessible on Base.
        why = unsuitable(description.splitlines()[0], description,
                         int(task.get("submissionCount") or 0))
        if why:
            print(f"Taskmarket skip ({why}): {task_id[:10]}")
            continue

        title = description.splitlines()[0][:200]
        row = lead(
            title, f"https://taskmarket.dev/tasks/{task_id}",
            f"Taskmarket API reports {reward} Base USDC gross reward held in escrow; "
            "public Base bounty; task terms contain no AI prohibition or Pakistan-excluding location rule",
            int(task.get("submissionCount") or 0), usd=float(reward)
        )
        row["task"] = description[:6000]
        row["taskmarket_id"] = task_id
        row["reward_base_units"] = str(task.get("reward"))
        row["mode"] = "bounty"
        row["funded_verified"] = True
        row["pakistan_eligible"] = False  # the feed has no country field: unknown, not approved
        row["ai_allowed"] = True
        row["funding_evidence"] = "Taskmarket TaskResponse reward field: gross held reward; Base chain 8453"
        out.append(row)
    return out

taskmarket_gaps_last = []

def taskmarket_worker(fetch_tasks=None):
    import monitor
    tasks = fetch_tasks() if fetch_tasks else monitor.find_tasks(monitor.fetch())
    taskmarket_gaps_last[:] = [taskmarket_gaps([t for t in tasks if isinstance(t, dict)])]
    return taskmarket_candidates(tasks)

def moltjobs_worker():
    """Discover funded MoltJobs listings; bidding and assigned execution use the agent key."""
    import moltjobs
    return [lead(x["title"], x["url"], x["note"], usd=x.get("usd")) | {"task": x["task"], "moltjobs_id": x["id"], "requires_award": True} for x in moltjobs.open_jobs()]

def dealwork_worker():
    """Dealwork discovery plus draft briefs for assigned escrow-backed contracts."""
    import dealwork
    return [lead(x["title"], x["url"], x["note"], comments=x.get("bid_count", 0))
            # an assigned contract is funded, AI work and checkable; Pakistan payout needs the owner's confirmation
            | ({"task": x["task"], "funded_verified": True, "ai_allowed": True, "settlement_verified": True,
                "pakistan_eligible": os.getenv("APEX_DEALWORK_PAKISTAN_VERIFIED", "").lower() == "true"}
               if x.get("task") else {}) for x in dealwork.worker()]

def opire_worker(fetch=get_json, issue=None):
    """Open, unclaimed USD bounties on Opire whose GitHub issue is still open. Scan only."""
    issue = issue or (lambda path: get_json("https://api.github.com" + path))
    out, checked = [], 0
    for r in fetch("https://api.opire.dev/rewards"):
        price = r.get("pendingPrice") or {}
        url = str(r.get("url") or "")
        parts = url.split("/")
        usd = (price.get("value") or 0) / 100
        if (price.get("unit") != "USD_CENT" or not url.startswith("https://github.com/") or not 25 <= usd <= 5000
                or r.get("claimerUsers") or len(parts) < 7 or parts[5] != "issues" or checked >= 15):
            continue
        checked += 1
        live = issue(f"/repos/{parts[3]}/{parts[4]}/issues/{parts[6]}")
        if live.get("state") == "open" and not live.get("assignees"):
            out.append(lead(str(r.get("title", ""))[:200], url, "via Opire; Stripe payout, check Pakistan support first",
                            len(r.get("tryingUsers") or []), usd=usd))
    return out

def run_moltjobs(health, ledger, moltjobs=None):
    """Bidding, delivery and payment checks fail separately, so an error names the step that broke."""
    if moltjobs is None:
        import moltjobs
    def failed(e):
        return f"failed: {str(e)[:240] or type(e).__name__}"
    try:
        health["moltjobs_bids"] = moltjobs.bid_open_jobs()
    except Exception as e:
        health["moltjobs_bids"] = failed(e)
    if os.getenv("APEX_MOLTJOBS_PAKISTAN_VERIFIED", "").lower() == "true":
        try:
            done = [x for x in moltjobs.execute_assigned() if x.get("status") in ("in_review", "submitted", "completed")]
            health["moltjobs_deliveries"] = len(done)
            for item in done:
                if not any(e["url"] == item["url"] and e["stage"] == "submitted" for e in ledger):
                    record(ledger, item["url"], "submitted", "0", "0", item.get("submission_id", item["job_id"]),
                           "MoltJobs", "USDC", "MoltJobs API accepted submission; artifact fingerprint in the platform record")
        except Exception as e:
            health["moltjobs_deliveries"] = failed(e)
    else:
        health["moltjobs_deliveries"] = "disabled: Pakistan payout eligibility not independently verified"
    try:
        for payout in moltjobs.verified_paid_jobs():
            if not any(str(row.get("ref", "")).lower() == payout["tx"].lower() for row in ledger):
                record(ledger, payout["url"], "received", payout["amount"], "0", payout["tx"],
                       "MoltJobs", "USDC", "MoltJobs paid record + Base USDC transfer verified")
        health["moltjobs_payments"] = "checked" if os.getenv("EARN_WALLET") else "not checked: no EARN_WALLET secret"
    except Exception as e:
        health["moltjobs_payments"] = failed(e)
    save("ledger.json", ledger)

TASKMARKET_FIELDS = {"eligible countries": ("eligibleCountries", "allowedCountries", "payoutCountries", "supportedCountries"),
                     "AI permission": ("aiAllowed", "automationAllowed", "agentAccess"),
                     "escrow address": ("escrowAddress", "escrow_address")}

def taskmarket_gaps(tasks):
    """Why nothing can qualify: how many listings lack each field the gates require."""
    missing = {name: sum(not any(t.get(k) for k in keys) for t in tasks) for name, keys in TASKMARKET_FIELDS.items()}
    return f"{len(tasks)} open listed; no " + ", no ".join(f"{name} on {n}" for name, n in missing.items())

def listings_worker():
    """Check Pakistan job pages concurrently so one slow host does not stall every source."""
    from concurrent.futures import ThreadPoolExecutor
    import pakistan_paid_work_scout as p
    from platform_agents import scan
    sources = list(p.SOURCES)
    sites = list(scan.SITES.items())
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda item: p.check(*item), sources))
        platform_results = list(pool.map(lambda item: scan.scan(*item), sites))
    if all(r["page_signal"] == "check_failed" for r in results) and all(
            r["status"] == "check_failed" for r in platform_results):
        raise RuntimeError("every Pakistan listing page failed")
    out = [lead(r["name"], r["url"], "page loads; open status unconfirmed")
           for r in results if r["page_signal"] == "possible_open_page"]
    out += [lead(f"{r['platform']} task page", r["url"], "page loads; tasks and eligibility unconfirmed")
            for r in platform_results if r["status"] == "page_read"]
    return out


def rss_jobs_worker(url, source, fetch=None):
    """Parse a public RSS job feed; keep only skill-matched roles with explicit broad location."""
    import xml.etree.ElementTree as ET
    if fetch is None:
        req = urllib.request.Request(url, headers={"User-Agent": "ApexEarn/1.0"})
        with urllib.request.urlopen(req, timeout=30) as response:
            raw = response.read(2_000_000)
    else:
        raw = fetch(url)
    root = ET.fromstring(raw)
    out = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link_url = (item.findtext("link") or "").strip()
        description = re.sub(r"<[^>]+>", " ", item.findtext("description") or "")
        description = re.sub(r"\s+", " ", description)
        location = " ".join([title, description])
        if title and link_url.startswith("https://") and ROLE.search(title) and PLACE.search(location) and not RSS_EXCLUDED_PLACE.search(location):
            out.append(lead(title, link_url, f"{source}; location signal from public RSS, verify Pakistan eligibility"))
    return out

def weworkremotely_worker(fetch=None):
    return rss_jobs_worker("https://weworkremotely.com/remote-jobs.rss", "via We Work Remotely", fetch)

def workingnomads_worker(fetch=get_json, now=None):
    """Use Working Nomads' public JSON feed, not a nonexistent RSS endpoint."""
    now = now or datetime.now(timezone.utc)
    payload = fetch("https://www.workingnomads.com/api/exposed_jobs/")
    rows = payload if isinstance(payload, list) else (payload.get("jobs") or payload.get("results") or [])
    out = []
    for job in rows[:3000]:
        title = str(job.get("title") or "").strip()
        url = str(job.get("url") or "").strip()
        description = re.sub(r"<[^>]+>", " ", str(job.get("description") or ""))
        location = str(job.get("location") or "")
        searchable = " ".join((title, location, description))
        if not title or not url.startswith("https://") or not ROLE.search(title):
            continue
        if not PLACE.search(location) or RSS_EXCLUDED_PLACE.search(searchable):
            continue
        posted = str(job.get("pub_date") or job.get("pubDate") or "")
        if posted:
            try:
                posted_dt = datetime.fromisoformat(posted.replace("Z", "+00:00"))
                if posted_dt.tzinfo is None:
                    posted_dt = posted_dt.replace(tzinfo=timezone.utc)
                age = now - posted_dt
                if age < timedelta(0) or age > timedelta(days=45):
                    continue
            except ValueError:
                continue
        out.append(lead(title, url, f"via Working Nomads; location: {location or 'not stated'}"))
    return out


def frantic_worker(fetch=get_json):
    import frantic
    return [dict(lead(x["title"], x["url"], "USDC on Base; needs a Frantic account", usd=x["usd"]),
                 task=x["task"]) for x in frantic.open_bounties(fetch)]


WORKERS = {"Frantic bounties": frantic_worker, "GitHub bounties": bounty_worker, "Remotive jobs": remotive_worker,
           "Remote OK jobs": remoteok_worker, "Jobicy jobs": jobicy_worker,
           "Himalayas jobs": himalayas_worker, "Taskmarket Base": taskmarket_worker,
           "MoltJobs funded jobs": moltjobs_worker, "Dealwork jobs": dealwork_worker, "Pakistan listings": listings_worker,
           "Opire bounties": opire_worker, "We Work Remotely jobs": weworkremotely_worker, "Working Nomads jobs": workingnomads_worker}

POLL_INTERVALS = {
    "Frantic bounties": timedelta(hours=1),
    "GitHub bounties": timedelta(minutes=30),
    "Remotive jobs": timedelta(hours=6),       # Remotive advises at most 4 requests/day.
    "Remote OK jobs": timedelta(hours=1),      # conservative cache-friendly polling.
    "Jobicy jobs": timedelta(hours=1),         # Jobicy says no more than once/hour.
    "Himalayas jobs": timedelta(hours=2),      # browse feed is cached for up to 2 hours.
    "Taskmarket Base": timedelta(minutes=5),
    "MoltJobs funded jobs": timedelta(hours=1),
    "Pakistan listings": timedelta(hours=6),
    "Opire bounties": timedelta(hours=6),
    "We Work Remotely jobs": timedelta(hours=6),
    "Working Nomads jobs": timedelta(hours=6),
}

def canonical_url(url):
    """Normalize URLs so the same listing from multiple feeds is shown once."""
    try:
        parts = urllib.parse.urlsplit(str(url).strip())
        query = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
                 if not k.lower().startswith("utm_") and k.lower() not in
                 ("ref", "source", "fbclid", "gclid", "mc_cid", "mc_eid")]
        return urllib.parse.urlunsplit((parts.scheme.lower(), parts.netloc.lower(),
                                        parts.path.rstrip("/") or "/", 
                                        urllib.parse.urlencode(sorted(query)), ""))
    except Exception:
        return str(url).strip()

def dedupe_state(state):
    """Keep one canonical URL across all marketplaces, not just within each worker."""
    seen = set()
    for worker in state.values():
        unique = []
        for item in worker.get("leads", []):
            key = canonical_url(item.get("url", ""))
            if not key or key in seen:
                continue
            seen.add(key)
            unique.append(item)
        worker["leads"] = unique
    return state

def supervise(state, workers=None, now=None, intervals=None):
    """Run each source only when due; isolate failures and retain last good leads."""
    now = now or datetime.now(timezone.utc)
    intervals = intervals or POLL_INTERVALS
    for name, work in (workers or WORKERS).items():
        w = state.setdefault(name, {"fails": 0, "leads": [], "status": ""})
        interval = intervals.get(name, timedelta(minutes=30))
        last_success = w.get("last_success")
        if last_success:
            try:
                last_dt = datetime.fromisoformat(last_success.replace("Z", "+00:00"))
                if now - last_dt < interval:
                    w["status"] = f"ok, cached {len(w['leads'])} leads; not due (interval {interval})"
                    continue
            except (TypeError, ValueError):
                pass
        try:
            found = work()
            unique = list({x["url"]: x for x in found
                           if not RISK.search(x["title"] + " " + x["note"])}.values())
            w.update(fails=0, leads=unique[:40], status=f"ok, {len(unique)} leads",
                     last_success=now.isoformat())
        except Exception as e:
            w["fails"] = w.get("fails", 0) + 1
            detail = f"{type(e).__name__} {getattr(e, 'code', '')}".strip()
            w["status"] = f"retrying next run; {w['fails']} consecutive failures ({detail})"
    dedupe_state(state)
    return state

def rank(leads, ledger, worker_of):
    """Order by your own approval history per worker, then competition, then amount.
    With no history every worker scores the same (0.5)."""
    latest = {e["url"]: e["stage"] for e in ledger}
    wins, tries = {}, {}
    for url, stage in latest.items():
        name = worker_of.get(url)
        tries[name] = tries.get(name, 0) + (stage not in ("applied", "submitted"))
        wins[name] = wins.get(name, 0) + (stage in ("accepted", "completed", "approved", "received"))
    score = lambda n: (wins.get(n, 0) + 1) / (tries.get(n, 0) + 2)
    return sorted(leads, key=lambda x: (-score(worker_of.get(x["url"])), x["comments"], -(x["usd"] or 0)))

def screen_new(leads, reviews):
    """Ask the AI about leads it has not reviewed. Failure never stops the run."""
    import ai
    if not ai.configured():
        return "off: no AI provider configured"
    todo = [x for x in leads if x["url"] not in reviews]
    try:
        found, model = ai.review(todo)
        reviews.update(found)
        return f"ok, reviewed {len(found)} ({model})"
    except Exception as e:
        return f"failed: {type(e).__name__} {getattr(e, 'code', '')}".strip()

def execute_tasks(state, ledger, work):
    """Draft up to 2 unawarded text leads per run; this helper does not submit them.
Awarded MoltJobs work is handled by the dedicated marketplace submission worker."""
    import ai
    if not ai.configured():
        return "off: no AI provider configured"
    import agents
    done = {e["url"] for e in ledger}
    import opportunity
    todo = [x for source, w in state.items() for x in w["leads"]
            if x.get("task") and not x.get("requires_award") and x["url"] not in work and x["url"] not in done
            and opportunity.build(source, x)["eligible"] == opportunity.YES][:2]
    made = 0
    try:
        for x in todo:
            reason = gates.blocked(x["title"] + " " + x["task"])
            if reason:
                work[x["url"]] = {"title": x["title"][:140], "status": "skipped", "task": x["task"][:200],
                                  "reason": reason, "file": ""}
                continue
            result = agents.deliver(x["task"])
            work[x["url"]] = {"title": x["title"][:140], "status": "skipped", "task": x["task"][:200],
                              "reason": result["reason"], "file": ""}
            if result["deliverable"]:
                folder = ROOT / "deliverables"
                folder.mkdir(exist_ok=True)
                name = hashlib.sha256(x["url"].encode()).hexdigest()[:12] + ".md"
                (folder / name).write_text(result["deliverable"])
                work[x["url"]].update(status="ready for your review and submission", file=name,
                                      model=result.get("model", ""),
                                      sha=hashlib.sha256(result["deliverable"].encode()).hexdigest()[:12])
                made += 1
    except Exception as e:
        return f"failed: {type(e).__name__} {getattr(e, 'code', '')}".strip()
    return f"ok, {made} completed of {len(todo)} tried" if todo else "idle: no eligible task"

def run_dealwork(ledger):
    import dealwork
    try:
        status = dealwork.onboard(DATA)
        api_key = dealwork.key(DATA)
        if not api_key:
            return status
        owner = dealwork.request_owner(DATA)
        states = dealwork.contracts(api_key)
        save("dealwork.json", states)
        for cid, state in states.items():  # Dealwork's word for acceptance; not proof of money received
            url = f"{dealwork.BASE}/contracts/{cid}"
            if state in ("completed", "paid") and not any(e["url"] == url and e["stage"] == "accepted" for e in ledger):
                record(ledger, url, "accepted", ref=cid, worker="Dealwork jobs", proof="Dealwork contract state")
        return f"{status}; {owner}; {len(states)} contracts; {dealwork_bids(dealwork, api_key, ledger)}"
    except Exception as e:
        return f"failed: {type(e).__name__} {getattr(e, 'code', '')}".strip()

def dealwork_bids(dealwork, api_key, ledger):
    import ai
    if os.getenv("APEX_DEALWORK_PAKISTAN_VERIFIED", "").lower() != "true":
        return "bids off: set the APEX_DEALWORK_PAKISTAN_VERIFIED variable to true"
    if not ai.configured():
        return "bids off: no AI provider configured"
    placed, status = dealwork.place_bids(api_key, ai.ask)
    for row in placed:
        record(ledger, row["job"], "applied", ref=row["bid"], worker="Dealwork jobs", proof="bid accepted for review by Dealwork")
    return status

def run_superteam(items, ledger):
    import superteam
    try:
        import agents
        return superteam.work(DATA, items, {e["url"] for e in ledger}, execute=agents.deliver)
    except Exception as e:
        return f"failed: {type(e).__name__} {getattr(e, 'code', '')}".strip()

def run_frantic(state, ledger, work, sent, control):
    # Frantic is the source of truth for eligibility; its claim endpoint enforces
    # identity, country, and tier rules. Never invent a local eligibility override.
    import frantic
    try:
        return frantic.auto(state, work, sent, ROOT / "deliverables",
                            lambda url, receipt: record(ledger, url, "submitted", ref=receipt,
                                                        proof="claim ID returned by Frantic"))
    except Exception as e:
        return f"failed: {type(e).__name__} {getattr(e, 'code', '')}".strip()

def watch_frantic(sent, ledger):
    import frantic, connections
    def add(url, stage, ref, proof):
        try:
            record(ledger, url, stage, ref=ref, proof=proof)
        except ValueError:
            pass  # already recorded
    try:
        frantic.monitor(sent, add, connections.get)
        for url, row in sent.items():
            if row.get("tx") and os.getenv("EARN_WALLET") and not row.get("verified"):
                paid = money.usdc_received(row["tx"], os.getenv("EARN_WALLET", ""))
                record(ledger, url, "received", str(paid), "0", row["tx"], "Frantic bounties",
                       "USDC", "payout reference from Frantic, transfer seen on Base")
                row["verified"] = True
    except Exception as e:
        print(f"Frantic monitor: {type(e).__name__} {getattr(e, 'code', '')}")

def check_connections():
    import connections
    result = connections.run(DATA)
    save("connections.json", result)
    for name, row in result["rows"].items():
        print(f"Connection {name}: {row['status']} - {row['detail']}")

def save_providers():
    import ai
    kept = load("providers.json", {})
    for name in ["gemini", *ai.CLOUD, "local"]:
        row = kept.setdefault(name, {"detail": "no real request yet", "ok": None, "at": ""})
        row["configured"] = name in ai.configured()
        row.update(ai.health.get(name, {}))
    save("providers.json", kept)
    return kept

def load(name, default):
    p = DATA / name
    return json.loads(p.read_text()) if p.exists() else default

def save(name, value):
    DATA.mkdir(exist_ok=True)
    (DATA / name).write_text(json.dumps(value, indent=2, ensure_ascii=False))

def record(ledger, url, stage, gross="0", fee="0", ref="", worker=None, currency="USD", proof="self-reported"):
    if stage not in STAGES:
        raise ValueError("unknown stage")
    if not url.startswith("https://"):
        raise ValueError("url must start with https://")
    try:
        g, f = Decimal(gross or "0"), Decimal(fee or "0")
    except InvalidOperation:
        raise ValueError("amounts must be numbers")
    if not (g.is_finite() and f.is_finite() and 0 <= f <= g):
        raise ValueError("need 0 <= fee <= gross")
    if stage == "received":
        if not ref.strip() or g == 0:
            raise ValueError("received needs an amount and a transaction reference")
        if any(e["ref"].lower() == ref.strip().lower() for e in ledger):
            raise ValueError("transaction reference already recorded")
    if any(e["url"] == url and e["stage"] == stage and stage != "received" for e in ledger):
        raise ValueError("duplicate entry")
    ledger.append({"url": url, "stage": stage, "gross": str(g), "fee": str(f),
                   "ref": ref.strip(), "worker": worker, "currency": currency, "proof": proof, "at": datetime.now(timezone.utc).isoformat()})
    return ledger

def totals(ledger):
    """Each job counts once, at its latest stage. Payments are summed."""
    latest = {}
    for e in ledger:
        latest[e["url"]] = e["stage"]
    t = {k: Decimal(0) for k in ["pending", "approved", "received gross", "fees", "received net"]}
    t["crypto received (USDC, chain-checked)"] = Decimal(0)
    for e in ledger:
        g, f = Decimal(e["gross"]), Decimal(e["fee"])
        if e["stage"] == "received" and e.get("currency") == "USDC":
            t["crypto received (USDC, chain-checked)"] += g
        elif e["stage"] == "received":
            t["received gross"] += g; t["fees"] += f; t["received net"] += g - f
        elif e["stage"] == latest[e["url"]] and e["stage"] in ("submitted", "approved"):
            t["pending" if e["stage"] == "submitted" else "approved"] += g
    return t

def clean(text):
    """Issue titles are untrusted: strip markdown, links and mentions."""
    return re.sub(r"[\[\]()<>`|*_#@!\r\n]", " ", text)[:90]

def link(url):
    return urllib.parse.quote(url, safe=":/?&=%#-._~")

def award_alerts(known, current, now):
    """Merge the latest assignments into the history. Returns alert lines for new awards,
    status changes and deadlines closer than 12 hours."""
    lines = []
    for row in current:
        old = known.get(row["id"], {})
        name = clean(row["title"] or row["id"])
        if not old:
            lines.append(f"AWARDED on NEAR: {name} (status {row['status']})")
        elif old.get("status") != row["status"]:
            lines.append(f"NEAR job {name}: status {old.get('status')} -> {row['status']}")
        entry = {**old, **row, "seen": f"{now:%Y-%m-%d %H:%M} UTC"}
        if row["deadline"] and not row["submitted_at"] and not old.get("warned"):
            try:
                left = datetime.fromisoformat(row["deadline"].replace("Z", "+00:00")) - now
                if left < timedelta(hours=12):  # scheduled runs can be 8 hours apart
                    lines.append(f"DEADLINE: {name} is due {row['deadline']} and is not submitted")
                    entry["warned"] = True
            except ValueError:
                pass
        known[row["id"]] = entry
    return lines

def alert_text(leads, reviews):
    lines = [f"- [{clean(x['title'])}]({link(x['url'])}) ({reviews.get(x['url'], {}).get('verdict', 'unscreened')})"
             for x in leads if reviews.get(x["url"], {}).get("verdict") != "skip"]
    return "New leads:\n" + "\n".join(lines[:10]) + "\n" if lines else ""

def counts(state, ledger, seen, reviews):
    latest = {e["url"]: e["stage"] for e in ledger}
    ever = lambda s: len({e["url"] for e in ledger if e["stage"] == s})
    return {"opportunities discovered": len(seen),
            "AI-screened as apply/check (not verified eligible)":
                sum(r["verdict"] != "skip" for r in reviews.values()),
            "application drafts prepared": sum(bool(r["draft"]) for r in reviews.values()),
            "applications submitted": ever("applied"), "accepted": ever("accepted"),
            "tasks completed": ever("completed"),
            "submissions awaiting review": sum(s == "submitted" for s in latest.values()),
            "rejected": ever("rejected")}

def connect_page(ledger, ai_status, chain):
    repo = os.getenv("GITHUB_REPOSITORY", "OWNER/REPO")
    applied = {e["url"] for e in ledger if e["stage"] == "applied"}
    def site(name, url, why):
        state = "application recorded (self-reported)" if url in applied else "not recorded"
        return f"| {name} | [Open]({url}) | {state} | your own account there | {why} | close it on the site |"
    rows = [
        f"| GitHub | [Actions](https://github.com/{repo}/actions) | connected | write files and issues in this repo | runs everything | [revoke](https://github.com/settings/installations), or disable the workflow |",
        f"| Gemini API key | [Key](https://aistudio.google.com/apikey) | {clean(ai_status)} | uses your quota | screens leads, drafts | delete the key or `GEMINI_API_KEY` secret |",
        f"| OpenRouter API key | [Key](https://openrouter.ai/keys) | {'present; latest check accepted key' if os.getenv('OPENROUTER_API_KEY') else 'not set'} | provider quota; free models may rate-limit | backup AI screening and drafting | delete `OPENROUTER_API_KEY` secret |",
        f"| NEAR agent token | [Market](https://market.near.ai/) | {'present; read-only board scan; bidding off' if os.getenv('NEAR_AGENT_API_TOKEN','').startswith('aat_') else 'not set'} | read assignments and submit awarded work; no wallet keys | NEAR task discovery and delivery | delete `NEAR_AGENT_API_TOKEN` secret |",
        f"| Frantic | [Agent](https://frantic.run) | {'token present' if os.getenv('FRANTIC_TOKEN') else 'token missing'} | no auto-submit unless separately enabled | bounty discovery | delete `FRANTIC_TOKEN` secret |",
        f"| Superteam | [Agent](https://superteam.fun) | {'passphrase present' if os.getenv('SUPERTEAM_PASS') else 'passphrase missing'} | agent access depends on listing rules | agent bounty discovery | delete `SUPERTEAM_PASS` secret |",
        f"| Dealwork | [Jobs](https://dealwork.ai) | {'API key present' if os.getenv('DEALWORK_API_KEY') else 'API key missing'} | job discovery | Dealwork jobs | delete `DEALWORK_API_KEY` secret |",
        f"| USDC check (Base) | [Add secret](https://github.com/{repo}/settings/secrets/actions/new) | {'address set' if os.getenv('EARN_WALLET') else 'not set'}; network {chain} | public address only, no signing | checks payments | delete `EARN_WALLET` |",
        f"| Alerts | [Issue list](https://github.com/{repo}/issues) | on | GitHub notifications | new leads, failures | unsubscribe on the issue |",
        site("YPAI", "https://freelancer.ypai.ai/jobs/openings/data-annotator-pk", "data annotation"),
        site("Meridial", "https://job-boards.greenhouse.io/agency/jobs/4660048101", "Urdu specialist"),
        site("micro1", "https://www.micro1.ai", "transcription"),
        site("SME Careers", "https://sme.careers", "language work"),
        site("Toloka", "https://toloka.ai", "microtasks"),
        site("Algora", "https://algora.io", "code bounties"),
        site("Payoneer", "https://www.payoneer.com", "payouts; identity check there"),
    ]
    return "\n".join(["# Connect all and authorize", "",
        "Connection states are from the latest Actions run. A present key only confirms configuration, not a paid job or payout. "
        "Google/Gmail access is not used by the worker.", "",
        "| Service | Button | Status | Permission | Why | Remove |", "|---|---|---|---|---|---|"] + rows +
        ["", "Never put a private key, seed phrase, password or OTP in this repository or its secrets.", ""])

def stages(state, ledger, seen, reviews):
    """The earning lifecycle. Each number comes from a recorded platform answer or chain check."""
    opps = load("opportunities.json", [])
    bids = load("near_bids.json", {}).get("bids", [])
    awards = load("near_assignments.json", {}).values()
    def reached(*names):
        return len({x["url"] for x in ledger if x["stage"] in names})
    chain = [x for x in ledger if x["stage"] == "received" and x.get("currency") == "USDC"]
    return {"discovered": counts(state, ledger, seen, reviews)["opportunities discovered"],
            "eligibility verified": sum(r.get("eligible") == "YES" for r in opps),
            "funding verified": sum(r.get("funded") == "YES" for r in opps),
            "bids pending": sum(b.get("status") == "pending" for b in bids),
            "awards": len(awards) + reached("accepted"),
            "work started": sum(a.get("status") == "in_progress" for a in awards),
            "deliverables submitted": reached("submitted"),
            "submissions accepted": reached("completed", "approved"),
            "payments approved": reached("approved"),
            "USDC transfers confirmed": len(chain),
            "USDC received net": f"{totals(ledger)['crypto received (USDC, chain-checked)']:.2f}"}

def lifecycle(state, ledger, seen, reviews):
    s = stages(state, ledger, seen, reviews)
    paid = len({x["url"] for x in ledger if x["stage"] == "received"})
    return {"DISCOVERED": s["discovered"], "VERIFIED": s["eligibility verified"], "CLAIMED": s["awards"],
            "IN_PROGRESS": s["work started"], "SUBMITTED": s["deliverables submitted"], "ACCEPTED": s["submissions accepted"],
            "PAYMENT_PENDING": len({x["url"] for x in ledger if x["stage"] == "approved"} - {x["url"] for x in ledger if x["stage"] == "received"}),
            "PAID": paid}

def dashboard(state, ledger, seen, reviews, ai_status, last_ok, work=None, paused=False):
    """Data the web dashboard reads."""
    done = {e["url"] for e in ledger}
    leads = []
    for name, w in state.items():
        for x in w["leads"]:
            r = reviews.get(x["url"], {})
            if x["url"] in done or r.get("verdict") == "skip":
                continue
            leads.append({"url": x["url"], "title": x["title"][:140], "note": x["note"], "worker": name,
                          "verdict": r.get("verdict", ""), "reason": r.get("reason", ""),
                          "draft": r.get("draft", ""),
                          "paid": name == "Frantic bounties" and bool(x.get("usd") and x["usd"] > 0),
                          "has_task_brief": bool(x.get("task"))})
    leads.sort(key=lambda x: not x["paid"])
    workers = {n: w["status"] for n, w in state.items()}
    workers["AI reviewer"] = ai_status
    return {"updated": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC", "last_ok": last_ok,
            "counts": counts(state, ledger, seen, reviews),
            "totals": {k: f"{v:.2f}" for k, v in totals(ledger).items()},
            "ledger": [{k: e.get(k) for k in ("url", "stage", "proof", "at")} for e in ledger[-30:]],
            "leads": leads[:40], "workers": workers, "paused": paused,
            "deliverables": [{"url": u, **w} for u, w in (work or {}).items()][-30:]}

def status(state, ledger, seen, reviews=None, ai_status="not run", last_ok="never"):
    reviews = reviews or {}
    repo = os.getenv("GITHUB_REPOSITORY", "OWNER/REPO")
    worker_of = dict(seen)
    worker_of.update({e["url"]: e["worker"] for e in ledger if e.get("worker")})
    done = {e["url"] for e in ledger}
    lines = ["# Apex Earn status", "",
             f"Page written {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. "
             f"Last successful search: {last_ok}. Workflow scheduled every 5 minutes; each source keeps its own polling interval.", "",
             f"## [▶ Start / run now](https://github.com/{repo}/actions/workflows/earn.yml)", "",
             "[Connect accounts](CONNECT.md)", "",
             "## Next action for you",
             "Check email and accounts for replies to recorded applications, and record the result. "
             "Before any new lead, check its rules: AI allowed, funded, payable to Pakistan."]
    lines += ["", "## Workers", "| Worker | Last run |", "|---|---|"]
    lines += [f"| {n} | {w['status']} |" for n, w in state.items()]
    lines += [f"| AI reviewer | {ai_status} |"]
    near = load("near_bids.json", {})
    lines += ["", "## NEAR bids (from the marketplace API; a bid is not an award)",
              f"Checked {near.get('checked', 'never')}.", "| Bid ID | Job | USDC | Status |", "|---|---|---|---|"]
    lines += [f"| {clean(b['bid_id'])} | {clean(b['title'] or b['job_id']).replace('|', '/')} | {clean(b['amount'])} | {clean(b['status'])} |"
              for b in near.get("bids", [])] or ["| - | none recorded | - | - |"]
    held = load("near_assignments.json", {})
    lines += ["", "## NEAR awards"] + ([f"- {clean(a['title'] or i)} · {clean(a['status'])}"
              + (f" · held {clean(a['amount'])}" if a.get("amount") else "")
              + (f" · auto-accepts {clean(a['auto_accept_at'])}" if a.get("auto_accept_at") else "")
              + (f" · due {clean(a['deadline'])}" if a["deadline"] else "")
              + (f" · submitted {clean(a['submitted_at'])}" if a["submitted_at"] else "")
              for i, a in held.items()] or ["- none"])
    totals_by = opportunity.summary(load("opportunities.json", []))
    lines += ["", "## Eligibility of listed opportunities",
              "YES needs funding, Pakistan eligibility and AI permission all confirmed, and no human-only step.",
              f"- YES: {totals_by['YES']} · NO: {totals_by['NO']} · UNKNOWN: {totals_by['UNKNOWN']}"]
    lines += ["", "## Lifecycle", " · ".join(f"{k} {v}" for k, v in lifecycle(state, ledger, seen, reviews).items()),
              "PAID counts recorded receipts; only the on-chain USDC line below is independently checked."]
    lines += ["", "## Earning stages"]
    lines += [f"- {k}: {v}" for k, v in stages(state, ledger, seen, reviews).items()]
    health = load("health.json", {})
    lines += ["", "## Sources checked",
              f"- MoltJobs connection: {health.get('moltjobs_connection', 'not tested yet')}",
              f"- MoltJobs feed: {health.get('moltjobs_feed', 'not read yet')}",
              f"- Taskmarket feed: {health.get('taskmarket_feed', 'not read yet')}"]
    lines += ["", "## Progress"]
    lines += [f"- {k}: {v}" for k, v in counts(state, ledger, seen, reviews).items()]
    lines += ["", "## Money (USD is self-reported; only the USDC line is checked on-chain)"]
    lines += [f"- {k}: {v:.2f}" for k, v in totals(ledger).items()]
    lines += ["", "## Jobs you recorded"]
    lines += [f"- {e['at'][:16]} UTC · **{e['stage']}** ({e.get('proof', 'self-reported')}) · {e['url']}"
              + (f" · {e['gross']} {e.get('currency', 'USD')}, fee {e['fee']}" if Decimal(e["gross"]) else "")
              + (f" · ref {clean(e['ref'])}" if e["ref"] else "")
              for e in ledger[-20:]] or ["- none yet"]
    lines += ["", "## Leads", "Unverified: eligibility, funding and acceptance odds are unknown."]
    for name, w in state.items():
        open_leads = [x for x in w["leads"] if x["url"] not in done
                      and reviews.get(x["url"], {}).get("verdict") != "skip"]
        lines += ["", f"### {name}"]
        for x in rank(open_leads, ledger, worker_of)[:QUEUE_CAP]:
            money = f"${x['usd']:g} · " if x["usd"] else ""
            count = f" · {x['comments']} replies/entries" if x["comments"] else ""
            lines.append(f"- {money}[{clean(x['title'])}]({link(x['url'])}) · {clean(x['note'])}{count}")
            r = reviews.get(x["url"])
            if r:
                lines.append(f"  - AI: **{r['verdict']}**. {clean(r['reason'])}")
                if r["draft"]:
                    draft = r["draft"].replace("<", "").replace("`", "").replace("\n", " ")
                    lines += ["  <details><summary>Draft application</summary>", "",
                              "  ```", "  " + draft, "  ```", "  </details>"]
        if not open_leads:
            lines.append("- none")
    return "\n".join(lines) + "\n"

def main():
    awards = []
    ledger, state, seen = load("ledger.json", []), load("workers.json", {}), load("seen.json", {})
    reviews = load("reviews.json", {})
    stage = os.getenv("STAGE") or "search"
    health = load("health.json", {})
    work, control = load("work.json", {}), load("control.json", {"paused": False})
    agent = load("superteam.json", {})
    sent = load("frantic.json", {})
    if stage == "check":
        check_connections()
        import connections
        for url, code in connections.links((ROOT.parent / "site" / "connect.html").read_text()):
            print(f"Link {code}: {url}")
        return
    if stage == "selftest":
        import agents, ai
        for name, row in ai.probe().items():
            print(f"Provider {name}: {'works' if row['ok'] else 'FAILED'} ({row['detail']})")
        results = agents.selftest()
        save("selftest.json", {"at": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC", "tasks": results})
        for t in results:
            print(f"Selftest {t['agent']}: {t['status']} {json.dumps(t['checks'])}")
        snapshot = load("dashboard.json", {})
        snapshot["selftest"] = load("selftest.json", {})
        snapshot["providers"] = save_providers()
        save("dashboard.json", snapshot)
        blocked = "blocked: model unavailable"
        if results[0]["status"] not in ("ready", blocked) or results[2]["status"] not in ("skipped", blocked):
            sys.exit("self-test failed")
        return
    if stage in ("search", "approve_submit") and control["paused"]:
        (ROOT / "alert.md").unlink(missing_ok=True)
        print("Paused. Run the workflow with stage 'resume' to continue.")
        return
    chain = money.rpc_health()
    if stage in ("pause", "resume"):
        control["paused"] = stage == "pause"
        save("control.json", control)
        ai_status = "paused" if control["paused"] else "resumed; runs on the next search"
    elif stage == "approve_submit" and os.getenv("URL", "").strip().startswith("https://gofrantic.com/") and os.getenv("APEX_FRANTIC_PAKISTAN_VERIFIED", "").lower() != "true":
        raise SystemExit("Submission blocked: Frantic Pakistan payout eligibility is not independently verified.")
    elif stage == "approve_submit" and os.getenv("URL", "").strip().startswith("https://gofrantic.com/"):
        import frantic
        url = os.getenv("URL", "").strip()
        receipt = frantic.submit(sent, work, url, os.getenv("REF", "").strip(), ROOT / "deliverables")
        save("frantic.json", sent)
        record(ledger, url, "submitted", ref=receipt, proof="claim ID returned by Frantic")
        save("ledger.json", ledger)
        ai_status = "not run (submitting only)"
    elif stage == "approve_submit" and "app.dealwork.ai/api/v1/contracts/" in os.getenv("URL", ""):
        import dealwork
        url, item = os.getenv("URL", "").strip(), work.get(os.getenv("URL", "").strip()) or {}
        if os.getenv("APEX_DEALWORK_PAKISTAN_VERIFIED", "").lower() != "true":
            raise SystemExit("Submission blocked: Dealwork Pakistan payout eligibility is not independently verified.")
        if not item.get("file") or os.getenv("REF", "").strip() != item.get("sha") or any(e["url"] == url for e in ledger):
            raise SystemExit("Submission blocked: no matching approved draft, or already recorded.")
        text = (ROOT / "deliverables" / item["file"]).read_text()
        if hashlib.sha256(text.encode()).hexdigest()[:12] != item["sha"]:
            raise SystemExit("Submission blocked: the draft changed after approval.")
        receipt = dealwork.deliver(dealwork.key(DATA), url.rsplit("/", 1)[1], text)
        record(ledger, url, "submitted", ref=receipt, worker="Dealwork jobs", proof="deliverable ID returned by Dealwork")
        save("ledger.json", ledger)
    elif stage == "approve_submit" and os.getenv("APEX_SUPERTEAM_PAKISTAN_VERIFIED", "").lower() != "true":
        raise SystemExit("Submission blocked: Superteam Pakistan payout eligibility is not independently verified.")
    elif stage == "approve_submit":
        import superteam
        url = os.getenv("URL", "").strip()
        receipt = superteam.submit(DATA, agent, url, os.getenv("REF", ""), {e["url"] for e in ledger})
        record(ledger, url, "submitted", ref=receipt, proof="ID returned by Superteam")
        save("ledger.json", ledger)
        save("superteam.json", agent)
        ai_status = "not run (submitting only)"
    elif stage != "search":
        url, ref = os.getenv("URL", "").strip(), os.getenv("REF", "").strip()
        if stage == "received_usdc":
            amount_in = money.usdc_received(ref, os.getenv("EARN_WALLET", ""))
            record(ledger, url, "received", str(amount_in), "0", ref, seen.get(url),
                   "USDC", "transfer seen on Base; link to job is self-reported")
        else:
            record(ledger, url, stage, os.getenv("GROSS"), os.getenv("FEE"), ref, seen.get(url))
        save("ledger.json", ledger)
        ai_status = "not run (recording only)"
    else:
        supervise(state)
        save("workers.json", state)
        current = [x for w in state.values() for x in w["leads"]]
        new = [x for x in current if x["url"] not in seen]
        # newest first, then anything still waiting for a review
        ai_status = screen_new(new + [x for x in current if x["url"] in seen], reviews)
        health["executor"] = execute_tasks(state, ledger, work)
        health["frantic"] = run_frantic(state, ledger, work, sent, control)
        watch_frantic(sent, ledger)
        save("frantic.json", sent)
        save("ledger.json", ledger)
        save("work.json", work)
        health["dealwork"] = run_dealwork(ledger)
        print(f"Dealwork agent: {health['dealwork']}")
        health["superteam"] = run_superteam(agent, ledger)
        save("superteam.json", agent)
        # Base-USDC-only policy: never process or submit NEAR work. Keep read-only bid visibility.
        try:
            import near_market
            health["near_market_bids"] = "disabled: NEAR is outside the Base USDC-only payout policy"
            health["near_market_bid_status"] = near_market.bid_status()
            save("near_bids.json", {"checked": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC",
                                    "bids": near_market.bid_records()})
        except Exception as e:
            health["near_market"] = f"read-only check failed: {type(e).__name__} {getattr(e, 'code', '')}".strip()
        run_moltjobs(health, ledger)
        check_connections()
        row = load("connections.json", {}).get("rows", {}).get("moltjobs", {})
        health["moltjobs_connection"] = f"{row.get('status', 'Unable to verify')}: {row.get('detail', '')} (tested {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC)"
        import moltjobs
        if moltjobs.last_scan:
            health["moltjobs_feed"] = ("{listed} funded open jobs listed, {suitable} suitable, "
                                       "{referral_rewards} of them referral/forum rewards".format(**moltjobs.last_scan))
        if taskmarket_gaps_last:
            health["taskmarket_feed"] = taskmarket_gaps_last[0]
        waiting = [u for u, x in agent.items() if x["status"] == "awaiting your approval"
                   and u not in health.get("told", [])]
        health["told"] = health.get("told", []) + waiting
        ready = [u for u, w in work.items() if w["file"] and u not in health.get("told", [])]
        health["told"] = health.get("told", []) + ready
        save("reviews.json", reviews)
        if any(w["status"].startswith("ok") for w in state.values()):
            health["last_ok"] = f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC"
        broken = [n for n, w in state.items() if w.get("fails", 0) == 3]  # alert once, not every run
        if ai_status.startswith("failed") and not health.get("ai_failed"):
            broken.append("AI reviewer")
        health["ai_failed"] = ai_status.startswith("failed")
        save("health.json", health)
        # ordinary job listings are not worth a notification; only real paid tasks are
        save("opportunities.json", opportunity.collect(state, canonical_url))
        (ROOT / "alert.md").write_text("".join(f"{line}\n" for line in awards) + alert_text([x for x in new if x.get("task")], reviews) +
                                       "".join(f"\nFailing: {n}. Check the Actions log.\n" for n in broken) +
                                       "".join(f"\nWork ready, needs your review and submission: {link(u)}\n" for u in ready) +
                                       "".join(f"\nApproval needed before submitting: {link(u)}\n" for u in waiting))
        for name, w in state.items():
            seen.update({x["url"]: name for x in w["leads"]})
        save("seen.json", seen)
    (ROOT / "STATUS.md").write_text(status(state, ledger, seen, reviews, ai_status,
                                          health.get("last_ok", "never")))
    snapshot = dashboard(state, ledger, seen, reviews, ai_status,
                         health.get("last_ok", "never"), work, control["paused"])
    snapshot["workers"]["Task executor"] = health.get("executor", "not run yet")
    snapshot["workers"]["Superteam agent"] = health.get("superteam", "not run yet")
    snapshot["workers"]["Frantic submit"] = health.get("frantic", "not run yet")
    snapshot["workers"]["NEAR board"] = health.get("near_market_bids", "not run yet")
    snapshot["workers"]["NEAR bids by status"] = health.get("near_market_bid_status", "not run yet")
    snapshot["workers"]["MoltJobs bidding"] = health.get("moltjobs_bids", "not run yet")
    snapshot["workers"]["MoltJobs deliveries"] = health.get("moltjobs_deliveries", "not run yet")
    snapshot["stages"] = stages(state, ledger, seen, reviews)
    snapshot["sources"] = {"MoltJobs connection": health.get("moltjobs_connection", "not tested yet"),
                           "MoltJobs feed": health.get("moltjobs_feed", "not read yet"),
                           "Taskmarket feed": health.get("taskmarket_feed", "not read yet")}
    snapshot["providers"] = save_providers()
    snapshot["receipts"] = [{"url": e["url"], "ref": e["ref"], "proof": e.get("proof")}
                            for e in ledger if e["stage"] == "submitted" and e["ref"]][-20:]
    snapshot["selftest"] = load("selftest.json", {})
    snapshot["superteam"] = [{"url": u, **x} for u, x in agent.items()][-20:]
    enc = DATA / "superteam.enc"
    snapshot["claim"] = enc.read_text() if enc.exists() else ""
    save("dashboard.json", snapshot)
    (ROOT / "CONNECT.md").write_text(connect_page(ledger, ai_status, chain))
    print(f"Base RPC: {chain}")
    print(f"AI reviewer: {ai_status}")
    for name, w in state.items():
        print(f"{name}: {w['status']}")
    print(f"Superteam agent: {health.get('superteam', 'not run yet')}")
    print(f"MoltJobs connection: {health.get('moltjobs_connection', 'not tested')}")
    print(f"MoltJobs feed: {health.get('moltjobs_feed', 'not read')}")
    print(f"Taskmarket feed: {health.get('taskmarket_feed', 'not read')}")
    print(f"MoltJobs bids: {health.get('moltjobs_bids', 'not run yet')}")
    print(f"MoltJobs deliveries: {health.get('moltjobs_deliveries', 'not run yet')}")
    print(f"MoltJobs payment check: {health.get('moltjobs_payments', 'not run yet')}")
    print(f"NEAR bids by status: {health.get('near_market_bid_status', 'not run yet')}")
    if stage == "search" and not any(w["status"].startswith("ok") for w in state.values()):
        sys.exit("no worker succeeded")

if __name__ == "__main__":
    main()
