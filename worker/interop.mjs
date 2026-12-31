// Official x402 client + a throwaway, unfunded key -> our handler -> the real testnet facilitator.
// Passing means the 402, the signed authorization and /verify are understood. Settlement is NOT tested.
import assert from "node:assert/strict";
import { generatePrivateKey, privateKeyToAccount } from "viem/accounts";
import { x402Client, x402HTTPClient } from "@x402/core/client";
import { ExactEvmScheme } from "@x402/evm/exact/client";
import { handle } from "./index.js";

const env = { X402_PAY_TO: privateKeyToAccount(generatePrivateKey()).address };
const buyer = privateKeyToAccount(generatePrivateKey()); // never stored, holds nothing
const client = new x402Client().register("eip155:84532", new ExactEvmScheme(buyer));
const http = new x402HTTPClient(client);
const request = (headers = {}) => new Request("https://apex-ai.malikjuttraja.workers.dev/api/route",
  { method: "POST", headers, body: JSON.stringify({ stops: [[0, 0], [10, 10], [10, 0], [0, 10]] }) });

const first = await handle(request(), env);
assert.equal(first.status, 402);
const required = http.getPaymentRequiredResponse((name) => first.headers.get(name), await first.json());
const headers = http.encodePaymentSignatureHeader(await http.createPaymentPayload(required));
const second = await handle(request(headers), env);
const body = await second.json();
console.log("real facilitator answer:", second.status, body.error);
assert.equal(second.status, 402);
assert.match(String(body.error), /insufficient|balance|funds/i);
