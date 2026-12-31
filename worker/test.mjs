import test from "node:test";
import assert from "node:assert/strict";
import { handle, optimise, requirements, checkReceipt, NETWORKS } from "./index.js";

const env = { X402_PAY_TO: "0x" + "1".repeat(40), ASSETS: null };
const stops = [[0, 0], [10, 10], [10, 0], [0, 10]];
const pay = btoa(JSON.stringify({ x402Version: 2, payload: { signature: "0x", authorization: {} } }));
const post = (headers = {}, body = JSON.stringify({ stops })) =>
  new Request("https://x/api/route", { method: "POST", headers, body });
const facilitator = (verify, settle, calls = []) => async (url) => {
  if (url.includes("base.org")) return new Response(JSON.stringify({ result: null }));
  calls.push(url.split("/").pop());
  return new Response(JSON.stringify(url.endsWith("verify") ? verify : settle));
};
const good = { success: true, transaction: "0x" + "a".repeat(64), network: "eip155:84532" };

test("optimiser removes crossings", () => assert.equal(optimise(stops).distance, 40));
test("unpaid request gets 402 with requirements", async () => {
  const res = await handle(post(), env);
  assert.equal(res.status, 402);
  const need = JSON.parse(atob(res.headers.get("PAYMENT-REQUIRED")));
  assert.equal(need.accepts[0].network, "eip155:84532");
  assert.equal(need.accepts[0].payTo, env.X402_PAY_TO);
  assert.equal(need.extensions.bazaar.info.input.method, "POST");
  assert.equal(need.extensions.bazaar.info.input.bodyType, "json");
});
test("Agent402 discovery manifest matches x402 v2 seller schema", async () => {
  const manifest = await handle(new Request("https://x/.well-known/x402"), env);
  assert.equal(manifest.status, 200);
  const doc = await manifest.json();
  assert.equal(doc.x402Version, 2);
  assert.equal(doc.resources[0].resource, "https://x/api/route");
  assert.equal(doc.resources[0].method, "POST");
  assert.equal(doc.resources[0].accepts[0].network, "eip155:84532");
  assert.equal(doc.resources[0].accepts[0].payTo, env.X402_PAY_TO);
  const spec = await handle(new Request("https://x/openapi.json"), env);
  assert.equal(spec.status, 200);
  const openapi = await spec.json();
  assert.equal(openapi.paths["/api/route"].post["x-payment-info"].price.amount, "0.001");
});
test("no receiving address means no charge and no service", async () =>
  assert.equal((await handle(post({ "PAYMENT-SIGNATURE": pay }), {})).status, 503));
test("bad input is refused before the facilitator is called", async () => {
  const calls = [];
  const res = await handle(post({ "PAYMENT-SIGNATURE": pay }, "{}"), env, facilitator({ isValid: true }, good, calls));
  assert.equal(res.status, 400);
  assert.deepEqual(calls, []);
});
test("invalid payment is never settled", async () => {
  const calls = [];
  const res = await handle(post({ "PAYMENT-SIGNATURE": pay }), env, facilitator({ isValid: false, invalidReason: "insufficient_funds" }, good, calls));
  assert.equal(res.status, 402);
  assert.deepEqual(calls, ["verify"]);
});
test("failed or receipt-less settlement delivers nothing", async () => {
  for (const settle of [{ success: false }, { success: true, transaction: "" }]) {
    const res = await handle(post({ "PAYMENT-SIGNATURE": pay }), env, facilitator({ isValid: true }, settle));
    assert.equal(res.status, 402);
    assert.equal((await res.json()).order, undefined);
  }
});
test("settled payment returns the answer and the transaction", async () => {
  const res = await handle(post({ "PAYMENT-SIGNATURE": pay }), env, facilitator({ isValid: true }, good));
  assert.equal(res.status, 200);
  assert.equal((await res.json()).payment.transaction, good.transaction);
  assert.ok(res.headers.get("PAYMENT-RESPONSE"));
});
test("facilitator outage delivers nothing", async () => {
  const res = await handle(post({ "PAYMENT-SIGNATURE": pay }), env, async () => new Response("down", { status: 500 }));
  assert.equal(res.status, 502);
});

test("testnet by default, mainnet only when asked exactly", () => {
  assert.equal(requirements(env).network, "eip155:84532");
  assert.equal(requirements({ ...env, X402_NETWORK: "mainnet" }).network, "eip155:84532");
  const live = requirements({ ...env, X402_NETWORK: "base" });
  assert.deepEqual([live.network, live.asset, live.extra.name], ["eip155:8453", NETWORKS.base.asset, "USD Coin"]);
});
test("receipt check reads the chain", async () => {
  const log = (amount, to = env.X402_PAY_TO) => ({ address: NETWORKS["base-sepolia"].asset, data: "0x" + amount.toString(16),
    topics: ["0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef", "0x" + "0".repeat(64), "0x" + to.slice(2).padStart(64, "0")] });
  const chain = (result) => async () => new Response(JSON.stringify({ result }));
  assert.equal(await checkReceipt(env, "0x1", chain({ status: "0x1", logs: [log(1000)] })), true);
  assert.equal(await checkReceipt(env, "0x1", chain({ status: "0x1", logs: [log(999)] })), false);
  assert.equal(await checkReceipt(env, "0x1", chain({ status: "0x0", logs: [log(1000)] })), false);
  assert.equal(await checkReceipt(env, "0x1", chain({ status: "0x1", logs: [log(1000, "0x" + "2".repeat(40))] })), false);
  assert.equal(await checkReceipt(env, "0x1", chain(null)), null);
});
test("contradicted settlement delivers nothing", async () => {
  const fetcher = async (url) => new Response(JSON.stringify(url.includes("base.org") ? { result: { status: "0x0", logs: [] } } : url.endsWith("verify") ? { isValid: true } : good));
  const res = await handle(post({ "PAYMENT-SIGNATURE": pay }), env, fetcher);
  assert.equal(res.status, 502);
  assert.equal((await res.json()).order, undefined);
});
test("rate limit, size limit and description", async () => {
  assert.equal((await handle(post(), { ...env, RATE_LIMIT: { limit: async () => ({ success: false }) } })).status, 429);
  assert.equal((await handle(post({ "content-length": "50000" }), env)).status, 413);
  const res = await handle(new Request("https://x/api"), env);
  assert.equal((await res.json()).price.testnet, true);
});

test("GET shows the terms but can never buy", async () => {
  const probe = await handle(new Request("https://x/api/route"), env);
  assert.equal(probe.status, 402);
  assert.equal((await probe.json()).accepts[0].amount, "1000");
  const calls = [];
  const paid = await handle(new Request("https://x/api/route", { headers: { "PAYMENT-SIGNATURE": pay } }), env, facilitator({ isValid: true }, good, calls));
  assert.equal(paid.status, 405);
  assert.deepEqual(calls, []);
});
