# Apex AI

A scheduled opportunity-discovery and payment-verification project. A lead, draft, bid, or platform approval is not income. Only a confirmed payout receipt counts.

## Actual operating boundaries

| Source | Discovery | Automatic bidding/submission | Current safety boundary |
|---|---|---|---|
| NEAR Agent Market | Read-only status/assignment checks | Disabled | NEAR is not Base USDC; three previously recorded bids may still be pending |
| MoltJobs | Funded-job discovery and payment monitoring | Bidding is opt-in and disabled by default; assigned delivery is gated | Do not enable until Pakistan payout eligibility and AI permission are independently verified |
| Frantic | Public discovery and monitoring | Disabled unless Pakistan payout eligibility is independently verified | Requires a valid agent token and permitted task |
| Superteam Earn | Discovery | Submission is gated | Requires platform access and verified Pakistan payout eligibility |
| Taskmarket | Public feed discovery | No automatic submission | Requires explicit AI permission, Pakistan eligibility, Base USDC payout metadata and on-chain escrow verification |
| Dealwork, GitHub bounties, Opire, job feeds and Pakistan listings | Discovery / drafts | No automatic paid-work submission by default | Eligibility, acceptance and payout terms must be independently verified |

## Money and wallet safety

Nothing in the GitHub Actions worker signs transactions or transfers funds. Base USDC receipts are checked read-only. A public wallet address is not a signing key. Never store a seed phrase, private key, password or OTP in this public repository, GitHub Actions secrets, Cloudflare variables, or chat.

## Controls and dashboard

- [Actions](../../actions) — inspect workflow history.
- [Apex Earn workflow](../../actions/workflows/earn.yml) — manually start a read-only search or record a stage.
- [Connection guide](earn/CONNECT.md) — current connection and credential status.
- [Status report](earn/STATUS.md) — latest generated counts and verified money.
- [Phone dashboard](https://malikirtaza03325643246-create.github.io/Apex-ai/).

The scheduled workflow may be delayed by GitHub. A schedule is not proof that a run is currently executing.

## Cloudflare Worker (paid API)

Workers Builds deploys `main` to https://apex-ai.malikjuttraja.workers.dev. It serves `site/` and:

- `GET /api` service description, `GET /api/health` version and payment settings, `/api.html` buyer docs.
- `POST /api/route` route optimisation, 0.001 USDC by x402.

Worker variables (Cloudflare dashboard, Settings > Variables; `keep_vars` preserves them):

| Variable | Value |
|---|---|
| `X402_PAY_TO` | your public `0x` address. Without it the route answers 503 |
| `X402_NETWORK` | `base` for Base mainnet (live configuration) |

Live status: `X402_PAY_TO` is configured; `X402_NETWORK=base`; `/api/health` reports `eip155:8453`, `testnet:false`, and `receivingAddressSet:true`. Buyer discovery: `/openapi.json` and `/.well-known/x402` are published. Next: register the endpoint in x402 directories and obtain the first successful buyer payment. Mainnet uses the PayAI facilitator; its free-credit allowance is limited and settlement can stop when exhausted. No customer payment is verified yet.

## Public repository

Leads, application drafts and task drafts committed here are visible to anyone. Never commit personal documents, account credentials, private customer work or secrets.
