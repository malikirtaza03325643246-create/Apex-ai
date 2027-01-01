"""Watch Base for USDC arriving at the API's public receiving address. Read-only: no key, no signing."""
import json, re, time, urllib.error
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

def patient(method, params, call=money.rpc, pause=time.sleep):
    """The public Base RPC rate-limits shared runners: wait and try again before giving up."""
    for wait in (5, 15, 30, 60):
        try:
            return call(method, params)
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            pause(wait)
    return call(method, params)

def listed(address, start, call=patient, step=9000, pause=time.sleep):
    """Transaction hashes of USDC transfers into `address`, from block `start` to 12 confirmations deep."""
    safe = int(call("eth_blockNumber", []), 16) - 11
    to = "0x" + address[2:].lower().rjust(64, "0")
    hashes = set()
    for low in range(start or safe - LOOKBACK, safe + 1, step):
        logs = call("eth_getLogs", [{"address": money.USDC, "topics": [money.TRANSFER, None, to],
                                     "fromBlock": hex(low), "toBlock": hex(min(low + step - 1, safe))}])
        hashes.update(log["transactionHash"] for log in logs)
        pause(1.5)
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
