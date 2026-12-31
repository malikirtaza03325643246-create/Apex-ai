// Official x402 client + a throwaway, unfunded key -> our handler -> the real testnet facilitator.
// Passing means the 402, the signed authorization and /verify are understood. Settlement is NOT tested.
import assert from "node:assert/strict";
import { generatePrivateKey, privateKeyToAccount } from "viem/accounts";
import { x402Client, x402HTTPClient } from "@x402/core/client";
import { ExactEvmScheme } from "@x402/evm/exact/client";
import { handle } from "./index.js";

for (const [name, chain] of [["base-sepolia", "eip155:84532"], ["base", "eip155:8453"]]) {
  const env = { X402_NETWORK: name, X402_PAY_TO: privateKeyToAccount(generatePrivateKey()).address };
  const buyer = privateKeyToAccount(generatePrivateKey()); // never stored, holds nothing
  const http = new x402HTTPClient(new x402Client().register(chain, new ExactEvmScheme(buyer)));
  const request = (headers = {}) => new Request("https://apex-ai.malikjuttraja.workers.dev/api/route",
    { method: "POST", headers, body: JSON.stringify({ stops: [[0, 0], [10, 10], [10, 0], [0, 10]] }) });

  const first = await handle(request(), env);
  assert.equal(first.status, 402);
  const required = http.getPaymentRequiredResponse((h) => first.headers.get(h), await first.json());
  const headers = http.encodePaymentSignatureHeader(await http.createPaymentPayload(required));
  const second = await handle(request(headers), env);
  const body = await second.json();
  console.log(`real facilitator answer on ${chain}:`, second.status, body.error);
  assert.equal(second.status, 402);
  assert.match(String(body.error), /insufficient|balance|funds/i);
}
