import test from "node:test";
import assert from "node:assert/strict";
import { handle, optimise } from "./index.js";

const env = { X402_PAY_TO: "0x" + "1".repeat(40), ASSETS: null };
const stops = [[0, 0], [10, 10], [10, 0], [0, 10]];
const pay = btoa(JSON.stringify({ x402Version: 2, payload: { signature: "0x", authorization: {} } }));
const post = (headers = {}, body = JSON.stringify({ stops })) =>
  new Request("https://x/api/route", { method: "POST", headers, body });
const facilitator = (verify, settle, calls = []) => async (url) => {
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
