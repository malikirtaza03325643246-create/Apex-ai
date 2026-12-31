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

## External GitHub bounty PR submission

Apex includes a token-gated external PR submitter. It is intentionally fail-closed:
it requires a prepared solution file, a task present in the current lead set, and
an explicit `eligible == YES` result from the funding, Pakistan payout and AI-policy
gates. It does not claim or merge a bounty.

To enable the submission stage, create a fine-grained GitHub token restricted to
the exact target repositories, with **Contents: Read and write** and
**Pull requests: Read and write**. Add it in this repository's
**Settings → Secrets and variables → Actions** as
`EXTERNAL_GITHUB_TOKEN`. Never paste the token into chat or commit it.

The `submit_external_pr` workflow stage accepts the task URL, target
`OWNER/REPO`, and a prepared filename under `earn/deliverables`. Without the
secret, the stage stops before making any external repository change. A created
PR is tracked separately; it is not proof of bounty acceptance or payment.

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

The public Worker dashboard is a separate deployment from this repository. Its live UI currently includes manual actions and task categories that may not match the latest repository safety gates. No Worker source/configuration is present in this repository, so a GitHub commit here does not deploy or update that Worker. Do not treat its buttons or displayed opportunities as proof of an accepted submission or payout.

## Public repository

Leads, application drafts and task drafts committed here are visible to anyone. Never commit personal documents, account credentials, private customer work or secrets.
