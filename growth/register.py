"""Submit Apex to verified free x402 directories. Sends public metadata only; never pays."""
import json, urllib.error, urllib.request

ORIGIN = "https://apex-ai.malikjuttraja.workers.dev"
ROUTE = ORIGIN + "/api/route"
NAME = "Apex Route Optimiser"
TEXT = ("Suggested round-trip order for 3-100 2D points. Straight-line distance heuristic (nearest neighbour + 2-opt), "
        "not road routing. POST {\"stops\": [[x,y],...]}. 0.001 USDC on Base via x402.")
AGENT = "apex-ai-listing/1.0 (+https://github.com/malikirtaza03325643246-create/Apex-ai)"

# All four endpoints below document free registration. No credentials or payment are sent.
DIRECTORIES = {
    "402index": ("https://402index.io/api/v1/register", {"url": ROUTE, "name": NAME, "protocol": "x402", "http_method": "POST",
                 "probe_body": json.dumps({"stops": [[0, 0], [10, 10], [10, 0]]}), "description": TEXT, "price_usd": 0.001,
                 "payment_asset": "USDC", "payment_network": "base", "category": "data", "provider": "Apex AI"}),
    "settled.tools": ("https://settled.tools/v1/submit", {"url": ROUTE}),
    "agent402": ("https://agent402.tools/api/index/register", {"origin": ORIGIN}),
    "x402dash": ("https://api.x402dash.com/v1/register", {"url": ROUTE, "name": NAME, "description": TEXT, "category": "data", "tags": ["routing", "x402"]}),
}

def submit(url, body, opener=urllib.request.urlopen):
    request = urllib.request.Request(url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "User-Agent": AGENT, "Accept": "application/json"})
    try:
        with opener(request, timeout=60) as response:
            return response.status, response.read(1500).decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read(600).decode("utf-8", "replace")
    except Exception as error:
        return None, type(error).__name__

if __name__ == "__main__":
    for name, (url, body) in DIRECTORIES.items():
        status, reply = submit(url, body)  # 402/paid responses are reported, never paid
        print(f"RESULT {name} HTTP {status}: {' '.join(reply.split())[:500]}")
