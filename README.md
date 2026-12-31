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

## Cloudflare Worker

Cloudflare Workers Builds deploys `main` to https://apex-ai.malikjuttraja.workers.dev (`wrangler.jsonc`). It serves `site/` and:

- `GET /api/health` - deployed version and payment settings.
- `POST /api/route` `{"stops": [[x, y], ...]}` - shortest round trip through 3-100 points, 0.001 test USDC by x402 on **Base Sepolia (testnet, no real money)**. It answers 503 until the Worker variable `X402_PAY_TO` holds a public receiving address. Settlement with test funds has not been run yet.

## Public repository

Leads, application drafts and task drafts committed here are visible to anyone. Never commit personal documents, account credentials, private customer work or secrets.
