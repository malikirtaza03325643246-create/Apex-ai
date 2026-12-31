"""Watch Base for USDC arriving at the API's public receiving address. Read-only: no key, no signing."""
import json, re, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path
import money

ROOT = Path(__file__).parent.parent
OUT = Path(__file__).parent / "data" / "payments.json"
API = "https://base.blockscout.com/api/v2/addresses/{}/token-transfers?type=ERC-20&filter=to&token=" + money.USDC
PRICE_UNITS = 1000
AUTHORIZATION = ("0xe3ee160e", "0xcf092995")  # USDC transferWithAuthorization, how x402 payments settle

def wallet():
    return re.search(r'"X402_PAY_TO":\s*"(0x[0-9a-fA-F]{40})"', (ROOT / "wrangler.jsonc").read_text()).group(1)

def listed(address, get=None, pages=5):
    get = get or (lambda url: json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "apex-ai/1.0"}), timeout=60)))
    url, rows = API.format(address), []
    for _ in range(pages):
        page = get(url)
        rows += page["items"]
        more = page.get("next_page_params")
        if not more:
            break
        url = API.format(address) + "".join(f"&{k}={v}" for k, v in more.items())
    return sorted({r.get("transaction_hash") or r.get("tx_hash") for r in rows})

def check(address, hashes, known, call=money.rpc):
    """Add only transfers the chain itself confirms. Unconfirmed ones are retried next run."""
    found = dict(known)
    for tx in hashes:
        if tx in found:
            continue
        try:
            amount = money.usdc_received(tx, address, call)
            sent = call("eth_getTransactionByHash", [tx])
        except Exception as error:
            print(f"not recorded yet: {tx}: {error}")
            continue
        sale = int(amount * 10**6) == PRICE_UNITS and str(sent.get("input", ""))[:10] in AUTHORIZATION
        found[tx] = {"usdc": str(amount), "kind": "api-price payment" if sale else "other incoming USDC",
                     "seen": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    return found

def summary(found):
    sales = [float(v["usdc"]) for v in found.values() if v["kind"] == "api-price payment"]
    other = [float(v["usdc"]) for v in found.values() if v["kind"] != "api-price payment"]
    return f"{len(sales)} API-price payments, {sum(sales):.3f} USDC; {len(other)} other incoming transfers, {sum(other):.6f} USDC"

if __name__ == "__main__":
    address = wallet()
    known = json.loads(OUT.read_text())["transfers"] if OUT.exists() else {}
    found = check(address, listed(address), known)  # an indexer or RPC failure fails the run visibly
    new = sorted(set(found) - set(known))
    if new or not OUT.exists():
        OUT.write_text(json.dumps({"transfers": found, "summary": summary(found)}, indent=1) + "\n")
    print("PAYMENTS:", summary(found))
    if new:
        Path("payment_alert.md").write_text("New USDC on Base, confirmed on chain:\n\n" + "".join(
            f"- {found[t]['usdc']} USDC ({found[t]['kind']}): https://basescan.org/tx/{t}\n" for t in new))
