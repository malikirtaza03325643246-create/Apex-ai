#!/usr/bin/env python3
"""Myceli Christmas bounty-specific preflight. Does not submit or sign."""
import os, sys, urllib.request
from urllib.error import URLError, HTTPError

X_POST = os.getenv("X_POST_URL", "").strip()
IMAGE = os.getenv("IMAGE_URL", "").strip()
SCENE = os.getenv("SCENE_DESCRIPTION", "").strip()

def check(url, image=False):
    if not url:
        return False, "missing"
    req = urllib.request.Request(url, method="GET", headers={"User-Agent":"Apex-Bounty-Preflight/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            ctype = r.headers.get("Content-Type", "")
            if image and not ctype.lower().startswith("image/"):
                return False, f"HTTP {r.status}, not image content-type ({ctype})"
            return 200 <= r.status < 300, f"HTTP {r.status}; {ctype}"
    except (HTTPError, URLError, TimeoutError) as e:
        return False, str(e)

def main():
    checks = []
    ok, detail = check(X_POST)
    checks.append(("X post URL", ok, detail))
    ok, detail = check(IMAGE, image=True)
    checks.append(("Public image URL", ok, detail))
    checks.append(("Scene description", bool(SCENE), "present" if SCENE else "missing"))
    passed = all(x[1] for x in checks)
    os.makedirs("reports", exist_ok=True)
    with open("reports/myceli-preflight.md","w",encoding="utf-8") as f:
        f.write("# Myceli Christmas — task-specific preflight\n\n")
        f.write("> This checks evidence availability only. It does not publish, submit, sign, or guarantee acceptance/payment.\n\n")
        for name, good, detail in checks:
            f.write(f"- [{'x' if good else ' '}] **{name}** — {detail}\n")
        f.write(f"\nResult: **{'EVIDENCE READY FOR MANUAL REVIEW' if passed else 'BLOCKED'}**\n")
    print(open("reports/myceli-preflight.md",encoding="utf-8").read())
    if not passed: sys.exit(2)

if __name__ == "__main__":
    main()
