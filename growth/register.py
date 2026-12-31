"""Submit Apex to free x402 directories. Public metadata only; never signs or pays."""
import json, urllib.error, urllib.request

ORIGIN = "https://apex-ai.malikjuttraja.workers.dev"
ROUTE = ORIGIN + "/api/route"
NAME = "Apex Route Optimiser"
TEXT = ("Suggested round-trip order for 3-100 two-dimensional points. Straight-line distance heuristic "
        "(nearest neighbour plus bounded 2-opt), not road routing. POST JSON {\"stops\": [[x,y],...]}. "
        "Price: 0.001 USDC on Base via x402 v2.")
AGENT = "apex-ai-listing/1.1 (+https://github.com/malikirtaza03325643246-create/Apex-ai)"

# Free directory submissions only. No credentials, signatures, or payments are sent.
DIRECTORIES = {
    "402index": ("https://402index.io/api/v1/register", {"url": ROUTE, "name": NAME, "protocol": "x402"}),
    "agent402": ("https://agent402.tools/api/index/register", {"origin": ORIGIN}),
    "x402dash": ("https://api.x402dash.com/v1/register", {"url": ROUTE}),
    "x402directory": ("https://x402directory.com/api/x402/list", {
        "url": ROUTE, "name": NAME, "description": TEXT, "category": "developer-tools"}),
}

def submit(url, body, opener=urllib.request.urlopen):
    request = urllib.request.Request(url, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "User-Agent": AGENT, "Accept": "application/json"})
    try:
        with opener(request, timeout=45) as response:
            return response.status, response.read(1200).decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read(600).decode("utf-8", "replace")
    except Exception as error:
        return None, type(error).__name__

if __name__ == "__main__":
    for name, (url, body) in DIRECTORIES.items():
        status, reply = submit(url, body)
        print(f"RESULT {name} HTTP {status}: {' '.join(reply.split())[:400]}")
