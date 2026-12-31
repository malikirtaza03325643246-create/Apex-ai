#!/usr/bin/env python3
"""Publish Apex's public x402 manifest to Agent Bazaar. Free, metadata-only."""
import json, time, urllib.request, urllib.error

ORIGIN = "https://apex-ai.malikjuttraja.workers.dev"
MANIFEST = ORIGIN + "/.well-known/x402.json"
SUBMIT = "https://bazaar.saylorinnovations.com/submit"

def get_manifest():
    req = urllib.request.Request(MANIFEST, headers={"User-Agent":"Apex-AI-AgentBazaar/1.0","Accept":"application/json"})
    with urllib.request.urlopen(req, timeout=20) as response:
        if response.status != 200:
            raise RuntimeError(f"manifest HTTP {response.status}")
        data = json.loads(response.read().decode("utf-8"))
    if data.get("x402Version") != 2 or not data.get("resources"):
        raise RuntimeError("manifest did not pass basic x402 v2 validation")
    for resource in data["resources"]:
        if not resource.get("url") or not resource.get("accepts"):
            raise RuntimeError("manifest resource missing url or accepts")
    return data

def main():
    last = None
    for attempt in range(18):
        try:
            get_manifest()
            break
        except Exception as exc:
            last = exc
            print(f"Waiting for Worker deployment ({attempt + 1}/18): {type(exc).__name__}")
            time.sleep(20)
    else:
        raise RuntimeError(f"Worker manifest did not become available: {last}")
    body = json.dumps({"manifestUrl": MANIFEST}).encode()
    req = urllib.request.Request(SUBMIT, data=body, headers={
        "Content-Type":"application/json", "Accept":"application/json",
        "User-Agent":"Apex-AI-AgentBazaar/1.0"
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            result = response.read(2000).decode("utf-8", "replace")
            print(f"Agent Bazaar HTTP {response.status}: {result}")
    except urllib.error.HTTPError as exc:
        print(f"Agent Bazaar HTTP {exc.code}: {exc.read(2000).decode('utf-8','replace')}")
        raise

if __name__ == "__main__":
    main()
