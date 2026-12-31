// Apex route-optimisation API, paid with x402 v2 on Base Sepolia (testnet: no real money).
// The Worker holds no key and signs nothing: the buyer signs, the facilitator verifies and settles.
export const NETWORK = "eip155:84532";
export const USDC = "0x036CbD53842c5426634e7929541eC2318f3dCF7e"; // Base Sepolia test USDC
export const PRICE = "1000"; // 0.001 USDC, 6 decimals
export const MAX_STOPS = 100;
const FACILITATOR = "https://x402.org/facilitator";

const b64 = (value) => btoa(String.fromCharCode(...new TextEncoder().encode(JSON.stringify(value))));
const unb64 = (text) => JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(text), (c) => c.charCodeAt(0))));
const reply = (status, body, headers = {}) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json", "cache-control": "no-store", ...headers } });

export function payTo(env) {
  return /^0x[0-9a-fA-F]{40}$/.test(env.X402_PAY_TO || "") ? env.X402_PAY_TO : null;
}

export function requirements(env) {
  return { scheme: "exact", network: NETWORK, amount: PRICE, asset: USDC, payTo: payTo(env),
    maxTimeoutSeconds: 60, extra: { name: "USDC", version: "2" } };
}

const length = (stops, order) =>
  order.reduce((sum, at, i) => (i ? sum + Math.hypot(stops[at][0] - stops[order[i - 1]][0], stops[at][1] - stops[order[i - 1]][1]) : 0), 0);

// Round trip from the first stop: nearest neighbour, then 2-opt until no swap shortens it (bounded).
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
  const res = await fetcher(`${env.X402_FACILITATOR || FACILITATOR}/${step}`, {
    method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify({ x402Version: 2, paymentPayload: payment, paymentRequirements: requirements(env) }),
  });
  const data = await res.json().catch(() => null);
  if (!data) throw new Error(`facilitator ${step} returned HTTP ${res.status}`);
  return data;
}

function paymentRequired(request, env, error) {
  const body = { x402Version: 2, error,
    resource: { url: request.url, description: "Shortest round trip through 3-100 points (POST {\"stops\": [[x, y], ...]})", mimeType: "application/json" },
    accepts: [requirements(env)] };
  return reply(402, body, { "PAYMENT-REQUIRED": b64(body) });
}

export async function handle(request, env, fetcher = fetch) {
  const { pathname } = new URL(request.url);
  if (pathname === "/api/health" && request.method === "GET")
    return reply(200, { ok: true, service: "apex-ai", version: env.CF_VERSION_METADATA?.id || null,
      x402: { network: NETWORK, testnet: true, priceBaseUnits: PRICE, receivingAddressSet: Boolean(payTo(env)) } });
  if (pathname !== "/api/route") return reply(404, { error: "not found" });
  if (request.method !== "POST") return reply(405, { error: "use POST" }, { allow: "POST" });
  if (!payTo(env)) return reply(503, { error: "payments are not configured: X402_PAY_TO is not set" });

  const header = request.headers.get("PAYMENT-SIGNATURE");
  if (!header) return paymentRequired(request, env, "payment required");
  let payment;
  try { payment = header.length < 8000 ? unb64(header) : null; } catch { payment = null; }
  if (!payment || payment.x402Version !== 2 || !payment.payload) return paymentRequired(request, env, "invalid payment header");

  // Reject bad input before any money moves.
  const text = await request.text();
  let stops = null;
  try { stops = text.length < 20000 ? readStops(JSON.parse(text)) : null; } catch { stops = null; }
  if (!stops) return reply(400, { error: `send {"stops": [[x, y], ...]} with 3 to ${MAX_STOPS} points; you were not charged` });

  try {
    const checked = await facilitator(env, "verify", payment, fetcher);
    if (checked.isValid !== true) return paymentRequired(request, env, checked.invalidReason || "payment not valid");
    const result = optimise(stops);
    const settled = await facilitator(env, "settle", payment, fetcher);
    // The answer is released only with a settlement transaction.
    if (settled.success !== true || !/^0x[0-9a-fA-F]{64}$/.test(settled.transaction || ""))
      return paymentRequired(request, env, settled.errorReason || "settlement failed");
    return reply(200, { ...result, payment: { network: NETWORK, testnet: true, transaction: settled.transaction } },
      { "PAYMENT-RESPONSE": b64(settled) });
  } catch (error) {
    console.error(JSON.stringify({ event: "x402_error", message: String(error.message || error) }));
    return reply(502, { error: "payment service unavailable; nothing was delivered" });
  }
}

export default {
  fetch(request, env) {
    return new URL(request.url).pathname.startsWith("/api/") ? handle(request, env) : env.ASSETS.fetch(request);
  },
};
