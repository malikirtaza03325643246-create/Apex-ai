"""Browser test of site/index.html on an emulated Android phone. Network is faked.
Run: python earn/browser_check.py [screenshot.png]"""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent.parent
URL = "https://malikirtaza03325643246-create.github.io/Apex-ai/"
data = json.loads((ROOT / "earn/data/dashboard.json").read_text())
import os, subprocess
os.environ["SUPERTEAM_PASS"] = "correct-horse-battery-staple-99"
sys.path[:0] = [str(ROOT / "earn")]
import superteam
data["superteam"] = [{"url": "https://superteam.fun/earn/listing/x", "title": "Agent listing", "reward": "10 USDC",
                      "deadline": "2027-01-01", "status": "awaiting your approval", "reason": "", "sha": "abc",
                      "draft": superteam.crypt("SECRET DRAFT اردو")}]
data["claim"] = superteam.crypt(json.dumps({"claimCode": "CODE123"}))
data["paused"] = True
data["deliverables"] = [{"url": "https://x.test/t", "title": "Sample task", "status": "ready",
                         "reason": "", "file": "abc.md"}]
data["leads"].insert(0, {"url": "javascript:alert(1)", "title": "<img src=x onerror=alert(1)>",
                         "note": "n", "worker": "w", "verdict": "", "reason": "", "draft": ""})
data["leads"].insert(0, {"url": "https://x.test/paid", "title": "Paid bounty", "note": "n", "worker": "w",
                         "verdict": "", "reason": "", "draft": "", "paid": True})
data["providers"] = {"local": {"configured": True, "ok": True, "detail": "qwen2.5:3b", "at": "now"}}
data["receipts"] = [{"url": "https://x.test/paid", "ref": "claim-1", "proof": "test"}]

def serve(route):
    u = route.request.url
    if u.startswith(URL):
        return route.fulfill(body=(ROOT / "site/index.html").read_text(), content_type="text/html")
    if "raw.githubusercontent" in u:
        body = data
    elif "api.github.com" in u:
        body = {"workflow_runs": [{"conclusion": "success", "created_at": "2026-12-26T08:00:00Z"}]}
    elif "mainnet.base.org" in u:
        body = {"result": hex(2_500_000)}
    elif "models?" in u:
        body = {"models": [{"name": "models/gemini-3-flash", "supportedGenerationMethods": ["generateContent"]}]}
    elif "generateContent" in u:
        body = {"candidates": [{"content": {"parts": [{"text": "DRAFT OK"}]}}]}
    else:
        return route.abort()
    route.fulfill(json=body, headers={"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*"})

with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(**p.devices["Pixel 7"])
    ctx.route("**/*", serve)
    page = ctx.new_page()
    errors, dialogs = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    page.goto(URL)
    page.wait_for_selector("#counts .stat")
    if len(sys.argv) > 1:
        page.screenshot(path=sys.argv[1])
    assert page.locator("#leads a[href^=javascript], #leads img").count() == 0
    assert "Run workflow" in page.inner_text("main")
    assert "Paid bounty" in page.inner_text("#paid") and "Paid bounty" not in page.inner_text("#leads")
    assert "working" in page.inner_text("#providers") and "claim-1" in page.inner_text("#receipts")
    assert page.is_visible("#paused") and "Sample task" in page.inner_text("#deliv")
    assert page.get_attribute("#start", "href").endswith("/actions/workflows/earn.yml")
    page.get_by_role("button", name="CONNECT ALL").tap()
    assert page.is_visible("#accounts") and not page.is_visible("#leads")
    page.tap("#wbtn")  # plain Chrome: no wallet
    assert "no wallet" in page.inner_text("#wstat")
    assert page.get_attribute("#mm", "href").startswith("https://metamask.app.link/dapp/")
    page.evaluate("window.asked=[];window.ethereum={request:async r=>{asked.push(r.method);return r.method=='eth_requestAccounts'?['0x'+'a'.repeat(40)]:null}}")
    page.tap("#wbtn")
    page.wait_for_selector("#wstat:has-text('2.50')")
    page.tap("#wout")
    assert page.evaluate("asked") == ["eth_requestAccounts", "wallet_revokePermissions"]
    page.get_by_role("button", name="LIVE DASHBOARD").tap()
    assert page.is_visible("#leads") and not page.is_visible("#accounts")
    page.get_by_role("button", name="CONNECT ALL").tap()
    page.fill("#pass", "wrong"); page.tap("#claim")
    page.wait_for_selector("#claimout:has-text('Wrong passphrase')")
    page.fill("#pass", os.environ["SUPERTEAM_PASS"]); page.tap("#claim")
    page.wait_for_selector("#claimout a[href$='/claim/CODE123']")
    page.get_by_role("button", name="LIVE DASHBOARD").tap()
    page.get_by_role("button", name="Read the draft").tap()
    page.wait_for_selector("#agent pre:has-text('SECRET DRAFT اردو')")
    page.fill("#task", "Translate: hello"); page.fill("#key", "test-key")
    page.tap("#go")
    assert "tick the box" in page.inner_text("#gstat")
    page.check("#allowed"); page.tap("#go")
    page.wait_for_selector("#out:not([hidden])")
    assert page.inner_text("#out") == "DRAFT OK"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "sideways scroll"
    assert not errors and not dialogs, (errors, dialogs)
    browser.close()
print("dashboard: all Android-emulation checks passed")
