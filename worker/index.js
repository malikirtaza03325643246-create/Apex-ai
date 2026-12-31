// Apex route-optimisation API, paid per call with x402 v2 in USDC on Base.
// The Worker holds no key and signs nothing: the buyer signs, a facilitator verifies and settles.
export const NETWORKS = {
  "base-sepolia": { id: "eip155:84532", asset: "0x036CbD53842c5426634e7929541eC2318f3dCF7e", name: "USDC",
    facilitator: "https://x402.org/facilitator", rpc: "https://sepolia.base.org", testnet: true },
  base: { id: "eip155:8453", asset: "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", name: "USD Coin",
    facilitator: "https://facilitator.payai.network", rpc: "https://mainnet.base.org", testnet: false },
};
export const PRICE = "1000"; // 0.001 USDC, 6 decimals
export const MAX_STOPS = 100;
const MAX_BODY = 20000;
const TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef";

export const network = (env) => NETWORKS[env.X402_NETWORK] || NETWORKS["base-sepolia"];

const b64 = (value) => btoa(String.fromCharCode(...new TextEncoder().encode(JSON.stringify(value))));
const unb64 = (text) => JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(text), (c) => c.charCodeAt(0))));
const reply = (status, body, headers = {}) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json", "cache-control": "no-store", ...headers } });

export function payTo(env) {
  return /^0x[0-9a-fA-F]{40}$/.test(env.X402_PAY_TO || "") ? env.X402_PAY_TO : null;
}

export function requirements(env) {
  const net = network(env);
  return { scheme: "exact", network: net.id, amount: PRICE, asset: net.asset, payTo: payTo(env),
    maxTimeoutSeconds: 60, extra: { name: net.name, version: "2" } };
}

const length = (stops, order) =>
  order.reduce((sum, at, i) => (i ? sum + Math.hypot(stops[at][0] - stops[order[i - 1]][0], stops[at][1] - stops[order[i - 1]][1]) : 0), 0);

export function optimise(stops) {
  const d = (a, b) => Math.hypot(stops[a][0] - stops[b][0], stops[a][1] - stops[b][1]);
  const order = [0], left = new Set(stops.keys());
  left.delete(0);
  while (left.size) {
    let best = null;
    for (const i of left) if (best === null || d(order.at(-1), i) < d(order.at(-1), best)) best = i;
    order.push(best); left.delete(best);
  }
  order.push(0);
  for (let pass = 0, better = true; better && pass < 20; pass++) {
    better = false;
    for (let i = 1; i < order.length - 2; i++)
      for (let j = i + 1; j < order.length - 1; j++)
        if (d(order[i - 1], order[j]) + d(order[i], order[j + 1]) + 1e-9 < d(order[i - 1], order[i]) + d(order[j], order[j + 1])) {
          for (let a = i, b = j; a < b; a++, b--) [order[a], order[b]] = [order[b], order[a]];
          better = true;
        }
  }
  const given = [...stops.keys(), 0];
  return { order, distance: +length(stops, order).toFixed(4), distanceAsGiven: +length(stops, given).toFixed(4) };
}

export function readStops(body) {
  const stops = body && body.stops;
  const ok = Array.isArray(stops) && stops.length >= 3 && stops.length <= MAX_STOPS &&
    stops.every((p) => Array.isArray(p) && p.length === 2 && p.every((n) => Number.isFinite(n) && Math.abs(n) <= 1e6));
  return ok ? stops : null;
}

async function facilitator(env, step, payment, fetcher) {
  const res = await fetcher(`${env.X402_FACILITATOR || network(env).facilitator}/${step}`, {
    method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify({ x402Version: 2, paymentPayload: payment, paymentRequirements: requirements(env) }),
  });
  const data = await res.json().catch(() => null);
  if (!data) throw new Error(`facilitator ${step} returned HTTP ${res.status}`);
  return data;
}

export async function checkReceipt(env, tx, fetcher) {
  const net = network(env);
  try {
    const res = await fetcher(net.rpc, { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "eth_getTransactionReceipt", params: [tx] }) });
    const receipt = (await res.json()).result;
    if (!receipt) return null;
    const to = "0x" + payTo(env).slice(2).toLowerCase().padStart(64, "0");
    const paid = (receipt.logs || []).filter((l) => l.address.toLowerCase() === net.asset.toLowerCase() &&
      l.topics.length === 3 && l.topics[0] === TRANSFER && l.topics[2].toLowerCase() === to)
      .reduce((sum, l) => sum + BigInt(l.data), 0n);
    return receipt.status === "0x1" && paid >= BigInt(PRICE);
  } catch {
    return null;
  }
}

export function describe(request, env) {
  const net = network(env);
  return { service: "Apex route optimiser", endpoint: new URL("/api/route", request.url).href, method: "POST",
    input: { stops: `3 to ${MAX_STOPS} [x, y] points; the first is the start and end` },
    output: { order: "visit order", distance: "round-trip length", distanceAsGiven: "length in your order", payment: "settlement transaction" },
    price: { amount: "0.001", asset: "USDC", network: net.id, testnet: net.testnet }, protocol: "x402 v2",
    available: Boolean(payTo(env)), documentation: new URL("/api.html", request.url).href };
}

function paymentRequired(request, env, error) {
  const body = { x402Version: 2, error,
    resource: { url: request.url, description: "Shortest round trip through 3-100 points; send JSON with a stops array", mimeType: "application/json", serviceName: "Apex Route Optimiser", tags: ["routing", "route-optimisation", "logistics", "x402"] },
    accepts: [requirements(env)],
    extensions: { bazaar: {
      info: {
        input: { type: "http", method: "POST", bodyType: "json", body: { stops: [[0, 0], [10, 10], [10, 0], [0, 10]] } },
        output: { type: "json", example: { order: [0, 2, 1, 3, 0], distance: 40, distanceAsGiven: 48.2843 } }
      },
      schema: {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        type: "object",
        properties: {
          input: { type: "object", properties: {
            type: { type: "string", const: "http" },
            method: { type: "string", const: "POST" },
            bodyType: { type: "string", const: "json" },
            body: { type: "object", properties: { stops: { type: "array", minItems: 3, maxItems: 100, items: { type: "array", minItems: 2, maxItems: 2, items: { type: "number" } } } }, required: ["stops"] }
          }, required: ["type", "method", "bodyType", "body"], additionalProperties: false },
          output: { type: "object", properties: { type: { type: "string", const: "json" }, example: { type: "object" } }, required: ["type"] }
        },
        required: ["input", "output"]
      }
    } }
  };
  return reply(402, body, { "PAYMENT-REQUIRED": b64(body) });
}

export async function handle(request, env, fetcher = fetch) {
  const { pathname } = new URL(request.url);
  if (request.method === "GET" && pathname === "/.well-known/x402.json") {
    const origin = new URL(request.url).origin;
    return reply(200, { x402Version: 2, resources: [{
      url: new URL("/api/route", origin).href,
      description: "Optimise a round-trip route through 3-100 two-dimensional stops. Returns visit order and route lengths using nearest-neighbour plus bounded 2-opt. Not road routing.",
      accepts: [requirements(env)]
    }] });
  }
  if (request.method === "GET" && pathname === "/.well-known/x402") {
    const origin = new URL(request.url).origin;
    return reply(200, { x402Version: 2, resources: [{
      resource: new URL("/api/route", origin).href,
      method: "POST",
      description: "Optimise a round-trip route through 3-100 two-dimensional stops. Returns visit order and route lengths. Heuristic nearest-neighbour plus bounded 2-opt.",
      accepts: [requirements(env)]
    }] });
  }
  if (request.method === "GET" && pathname === "/openapi.json")
    return reply(200, {
      openapi: "3.1.0",
      info: { title: "Apex Route Optimiser API", version: "1.0.0",
        description: "Paid route-order optimisation for 3-100 two-dimensional points. Nearest-neighbour plus bounded 2-opt heuristic; not guaranteed globally optimal. x402 v2 USDC on Base mainnet." },
      servers: [{ url: new URL("/", request.url).origin }],
      paths: {
        "/api/route": { post: {
          operationId: "optimiseRoute", summary: "Optimise a round-trip route",
          description: "The first point is the start and end. Payment is required before the result is delivered.",
          "x-payment-info": { protocols: ["x402"], price: { mode: "fixed", currency: "USD", amount: "0.001" } },
          requestBody: { required: true, content: { "application/json": { schema: {
            type: "object", required: ["stops"], additionalProperties: false,
            properties: { stops: { type: "array", minItems: 3, maxItems: 100,
              items: { type: "array", minItems: 2, maxItems: 2, items: { type: "number" } } } }
          }, example: { stops: [[0,0],[10,10],[10,0],[0,10]] } } } },
          responses: { "200": { description: "Optimised route and settlement transaction." },
            "402": { description: "x402 v2 payment required." }, "400": { description: "Invalid input; not charged." },
            "429": { description: "Rate limited." }, "502": { description: "Payment facilitator unavailable." } }
        } },
        "/api/health": { get: { operationId: "health", security: [], responses: { "200": { description: "Live service status." } } } }
      }
    });
  if (pathname === "/api/health" && request.method === "GET")
    return reply(200, { ok: true, service: "apex-ai", version: env.CF_VERSION_METADATA?.id || null,
      x402: { network: network(env).id, testnet: network(env).testnet, priceBaseUnits: PRICE, receivingAddressSet: Boolean(payTo(env)) } });
  if (pathname === "/api" && request.method === "GET") return reply(200, describe(request, env));
  if (pathname !== "/api/route") return reply(404, { error: "not found" });
  if (request.method === "GET" && payTo(env) && !request.headers.get("PAYMENT-SIGNATURE")) return paymentRequired(request, env, "payment required; send POST");
  if (request.method !== "POST") return reply(405, { error: "use POST" }, { allow: "POST" });
  if (env.RATE_LIMIT) {
    const { success } = await env.RATE_LIMIT.limit({ key: request.headers.get("CF-Connecting-IP") || "unknown" });
    if (!success) return reply(429, { error: "too many requests" }, { "retry-after": "60" });
  }
  if (Number(request.headers.get("content-length") || 0) > MAX_BODY) return reply(413, { error: "request too large; you were not charged" });
  if (!payTo(env)) return reply(503, { error: "payments are not configured: X402_PAY_TO is not set" });
  const header = request.headers.get("PAYMENT-SIGNATURE");
  if (!header) return paymentRequired(request, env, "payment required");
  let payment;
  try { payment = header.length < 8000 ? unb64(header) : null; } catch { payment = null; }
  if (!payment || payment.x402Version !== 2 || !payment.payload) return paymentRequired(request, env, "invalid payment header");
  const text = await request.text();
  let stops = null;
  try { stops = text.length < MAX_BODY ? readStops(JSON.parse(text)) : null; } catch { stops = null; }
  if (!stops) return reply(400, { error: `send {"stops": [[x, y], ...]} with 3 to ${MAX_STOPS} points; you were not charged` });
  try {
    const checked = await facilitator(env, "verify", payment, fetcher);
    if (checked.isValid !== true) return paymentRequired(request, env, checked.invalidReason || "payment not valid");
    const result = optimise(stops);
    const settled = await facilitator(env, "settle", payment, fetcher);
    if (settled.success !== true || !/^0x[0-9a-fA-F]{64}$/.test(settled.transaction || ""))
      return paymentRequired(request, env, settled.errorReason || "settlement failed");
    const receiptVerified = await checkReceipt(env, settled.transaction, fetcher);
    console.log(JSON.stringify({ event: "x402_settled", network: network(env).id, transaction: settled.transaction, receiptVerified }));
    if (receiptVerified === false) return reply(502, { error: "the chain does not show this payment; nothing was delivered", transaction: settled.transaction });
    return reply(200, { ...result, payment: { network: network(env).id, testnet: network(env).testnet, transaction: settled.transaction, receiptVerified } },
      { "PAYMENT-RESPONSE": b64(settled) });
  } catch (error) {
    console.error(JSON.stringify({ event: "x402_error", message: String(error.message || error) }));
    return reply(502, { error: "payment service unavailable; nothing was delivered" });
  }
}

export default {
  fetch(request, env) {
    return /^(?:\/api(?:\/|$)|\/openapi\.json$|\/.well-known\/x402(?:\.json)?$)/.test(new URL(request.url).pathname) ? handle(request, env) : env.ASSETS.fetch(request);
  },
};
