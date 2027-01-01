"""Watch Base for USDC arriving at the API's public receiving address. Read-only: no key, no signing."""
import json, re, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
import money

ROOT = Path(__file__).parent.parent
OUT = Path(__file__).parent / "data" / "payments.json"
LOOKBACK = 150000  # first run: about three and a half days of Base blocks
PRICE_UNITS = 1000
AUTHORIZATION = ("0xe3ee160e", "0xcf092995")  # USDC transferWithAuthorization, how x402 payments settle

def wallet():
    return re.search(r'"X402_PAY_TO":\s*"(0x[0-9a-fA-F]{40})"', (ROOT / "wrangler.jsonc").read_text()).group(1)

# Free public Base endpoints. Shared runners are often rate-limited on one of them, so try the next.
ENDPOINTS = ("https://mainnet.base.org", "https://base-rpc.publicnode.com", "https://base.drpc.org",
             "https://1rpc.io/base")

def ask(url, method, params):
    req = urllib.request.Request(url, data=json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "apex-earn"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["result"]  # an RPC error has no result and counts as a failure

def patient(method, params, ask=ask, pause=time.sleep):
    """Try every endpoint, then wait and go round again. Raises if none ever answers."""
    for wait in (0, 10, 30):
        pause(wait)
        for url in ENDPOINTS:
            try:
                result = ask(url, method, params)
                if result is not None:
                    return result
            except (OSError, ValueError, KeyError) as e:
                error = f"{url}: {type(e).__name__} {getattr(e, 'code', '')}"
    raise RuntimeError(f"no Base endpoint answered {method} ({locals().get('error', 'empty result')})")

def listed(address, start, call=patient, step=2000, pause=time.sleep):
    """Transaction hashes of USDC transfers into `address`, from block `start` to 12 confirmations deep."""
    safe = int(call("eth_blockNumber", []), 16) - 11
    to = "0x" + address[2:].lower().rjust(64, "0")
    hashes = set()
    for low in range(start or safe - LOOKBACK, safe + 1, step):
        logs = call("eth_getLogs", [{"address": money.USDC, "topics": [money.TRANSFER, None, to],
                                     "fromBlock": hex(low), "toBlock": hex(min(low + step - 1, safe))}])
        hashes.update(log["transactionHash"] for log in logs)
        pause(0.5)
    return sorted(hashes), safe + 1

def check(address, hashes, known, call=patient):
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
    saved = json.loads(OUT.read_text()) if OUT.exists() else {}
    known, cursor = saved.get("transfers", {}), saved.get("next_block")
    hashes, next_block = listed(address, cursor)  # an RPC failure fails the run visibly
    found = check(address, hashes, known)
    new = sorted(set(found) - set(known))
    # do not move past a transfer that could not be confirmed, and do not commit on every quiet run
    if set(hashes) <= set(found) and (new or not cursor or next_block - cursor > 20000):
        OUT.write_text(json.dumps({"next_block": next_block, "transfers": found, "summary": summary(found)}, indent=1) + "\n")
    print(f"PAYMENTS: {summary(found)} (checked up to block {next_block - 1})")
    if new:
        Path("payment_alert.md").write_text("New USDC on Base, confirmed on chain:\n\n" + "".join(
            f"- {found[t]['usdc']} USDC ({found[t]['kind']}): https://basescan.org/tx/{t}\n" for t in new))
