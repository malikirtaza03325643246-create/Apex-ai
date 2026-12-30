"""Chain check for USDC payments on Base. Read-only: no keys, no signing."""
import json, re, urllib.request
from decimal import Decimal

RPC = "https://mainnet.base.org"
USDC = "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"  # Circle's native USDC on Base
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"

def rpc(method, params):
    req = urllib.request.Request(RPC, data=json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "apex-earn"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["result"]

def usdc_received(tx, wallet, call=rpc):
    """USDC that transaction `tx` moved into `wallet`. Raises if none."""
    if not re.fullmatch(r"0x[0-9a-fA-F]{64}", tx):
        raise ValueError("transaction hash must be 0x followed by 64 hex characters")
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", wallet):
        raise ValueError("EARN_WALLET must be a public address (0x + 40 hex), never a private key")
    if int(call("eth_chainId", []), 16) != 8453:
        raise ValueError("endpoint is not Base")
    receipt = call("eth_getTransactionReceipt", [tx])
    if not receipt or receipt.get("status") != "0x1":
        raise ValueError("transaction not found or failed")
    block_number = int(receipt.get("blockNumber", "0x0"), 16)
    latest_block = int(call("eth_blockNumber", []), 16)
    confirmations = latest_block - block_number + 1
    if block_number <= 0 or confirmations < 12:
        raise ValueError(f"payment not sufficiently confirmed on Base: {confirmations} confirmations; need 12")
    to = "0x" + wallet[2:].lower().rjust(64, "0")
    units = sum(int(l["data"], 16) for l in receipt["logs"]
                if l["address"].lower() == USDC and len(l["topics"]) == 3
                and l["topics"][0].lower() == TRANSFER and l["topics"][2].lower() == to
                and l["topics"][1].lower() != to)
    if not units:
        raise ValueError("no USDC to your wallet in this transaction")
    return Decimal(units) / Decimal(10**6)

def rpc_health(call=rpc):
    try:
        return "reachable" if int(call("eth_chainId", []), 16) == 8453 else "wrong network"
    except Exception as e:
        return f"unreachable ({type(e).__name__})"
