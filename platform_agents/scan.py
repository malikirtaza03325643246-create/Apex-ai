#!/usr/bin/env python3
"""Read-only public task-page scanner. It never signs up, submits, or impersonates a worker."""
import html
import json
import os
import re
import sys
import urllib.request
from html.parser import HTMLParser
from datetime import datetime, timezone

SITES = {
    "adwa": "https://adwadatasolutions.com/contribute/pakistan",
    "kaarkun": "https://kaarkun.com/en",
    "darepk": "https://dare.pk/",
}

class TextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.skip:
            self.skip -= 1
    def handle_data(self, data):
        if not self.skip and data.strip():
            self.parts.append(data.strip())

def scan(name, url):
    req = urllib.request.Request(url, headers={"User-Agent": "ApexTaskMonitor/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            raw = response.read(2_000_000).decode("utf-8", "replace")
            status = response.status
        parser = TextParser()
        parser.feed(raw)
        text = re.sub(r"\s+", " ", html.unescape(" ".join(parser.parts))).strip()
        snippets = []
        patterns = {
            "adwa": r"(?i)(open job listings|record short selfie videos|paid.*approved task|payouts.*working days)",
            "kaarkun": r"(?i)(work you can start today|conversation.*open now|Rs\s*\d+.*minute|usually within 24 hours)",
            "darepk": r"(?i)(tasks you can start today|withdraw.*JazzCash|processed within 24 hours|no deposit)",
        }
        for match in re.finditer(patterns[name], text):
            snippets.append(text[max(0, match.start()-100):min(len(text), match.end()+220)])
            if len(snippets) >= 8:
                break
        return {"platform": name, "url": url, "http_status": status,
                "checked_at_utc": datetime.now(timezone.utc).isoformat(),
                "page_text_chars": len(text), "evidence_snippets": snippets,
                "status": "page_read" if text else "empty_page",
                "warning": "Page availability is not proof of account eligibility, task acceptance, or payment."}
    except Exception as exc:
        return {"platform": name, "url": url,
                "checked_at_utc": datetime.now(timezone.utc).isoformat(),
                "status": "check_failed", "error": str(exc),
                "warning": "A failed fetch is not evidence that the platform has no tasks."}

def main():
    names = sys.argv[1:] or list(SITES)
    results = [scan(n, SITES[n]) for n in names]
    os.makedirs("reports/platforms", exist_ok=True)
    with open("reports/platforms/" + "-".join(names) + ".json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    with open("reports/platforms/" + "-".join(names) + ".md", "w", encoding="utf-8") as f:
        f.write("# Pakistan platform scan\n\n")
        for r in results:
            f.write(f"## {r['platform']} — {r['status']}\n\nURL: {r['url']}\n\n")
            if r.get("http_status"):
                f.write(f"HTTP: {r['http_status']} · Page text: {r['page_text_chars']} chars\n\n")
            for s in r.get("evidence_snippets", []):
                f.write(f"- {s}\n")
            if r.get("error"):
                f.write(f"Error: {r['error']}\n")
            f.write("\n")
        f.write("\nRead-only monitoring only. No signup, human task, identity check, submission, or payout was performed.\n")
    for r in results:
        print(f"{r['platform']}: {r['status']}")
if __name__ == "__main__":
    main()

# Monitor revision: enable a fresh push-triggered validation run.
