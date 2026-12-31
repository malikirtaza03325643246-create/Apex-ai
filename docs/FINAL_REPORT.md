# Apex-ai final report, 31 December 2026

**Money received: 0 USDC. Payment transaction hash: none exists.** No task passes the four earning gates, nothing was claimed, submitted or accepted.

## Blocker register

| ID | File / function | Root cause | Why it prevents earning | Solution | Can fix now | Approval needed | Proof test | Status |
|---|---|---|---|---|---|---|---|---|
| B1 | `worker/index.js` `payTo` | Worker variable `X402_PAY_TO` unset (a GitHub secret does not reach Cloudflare) | Paid route answers 503 | Set it in Cloudflare settings | No | Owner | `/api/health` `receivingAddressSet: true` | **Open** |
| B2 | Cloudflare variable `X402_NETWORK` | Testnet by default | Test USDC has no value | Set to `base` after B1 | No | Owner | mainnet 402 on live route | **Open** (code done, PR #7) |
| B3 | x402 settlement | No funded buyer wallet; no payment has ever settled | Settlement path unproven | One 0.001 USDC call from a separate wallet | No | Owner, spends money | real transaction hash | **Open** |
| B4 | No buyers | Nothing lists or advertises the service | No demand | After B1-B3, submit to x402 directories | Partly: `/api` and `/api.html` done | Owner (public posting) | a paid call from a stranger | **Open** |
| B5 | `earn/opportunity.py` `verdict` | No marketplace found names Pakistan | Everything stays UNKNOWN | Owner decides whether "no country limit in terms" is enough | No | Owner policy | gate tests | **Open** |
| B6 | `earn/earn.py` `taskmarket_candidates` | Feed has no country, AI-permission or escrow-address field | Cannot pass gates | Needs platform data or B5 decision | No | B5 | live feed count | **Open** |
| B7 | `earn/moltjobs.py` | All 10 funded jobs are forum referral rewards | No suitable work | Keep watching | Yes (watching) | none | feed line in STATUS.md | **Open (market)** |
| B8 | NEAR bids | 3 bids pending; payout is on NEAR, not Base | No award yet | Wait, or withdraw with owner's yes | Withdraw: yes | Owner | NEAR read-back | **Open** |
| B9 | Taskmarket submission | Needs a wallet signing key in the runner | Cannot submit | Dedicated empty wallet, only if a task ever qualifies | No | Owner | signed submission receipt | **Open** |
| B10 | Superteam | Human claim and KYC; current listings humans-only; `SUPERTEAM_PASS` unset | No agent listing to enter | Add secret, watch | Watching | Owner | agent listing count > 0 | **Open** |
| B11 | Algora, Opire, IssueHunt, Bountycaster, Dework | No verified claim/submit API or escrow; Algora and Opire pay fiat | Cannot automate safely | Manual pull requests only | No | Owner | n/a | **Open** |
| B12 | BaseBounty, BasedAgents, Claw Earn | No open funded task seen; Claw Earn needs a stake | Nothing to do without spending | Re-check later; no stake | No | n/a | open funded task exists | **Open (market)** |
| B13 | `earn/submitter.py` (PR #6) | Writes a branch directly into the target repository, no fork step | Fails on repositories the owner cannot write to | Fork, then cross-repository PR | Yes, after PR #6 is merged | Token from owner | PR on a third-party repo | **Open** |
| B14 | `worker/index.js` | No mainnet support, receipt check or rate limit | Could not sell for real | Implemented | done | none | 12 Worker tests; both facilitators answered | **Fixed** (PR #7) |
| B15 | `wrangler.jsonc` | Docs page shadowed `/api` | Description unreachable | `run_worker_first` | done | none | production check | **Fixed** (`46a3f66`) |
| B16 | `wrangler.jsonc` | No `ASSETS` binding | Unknown URLs crashed (error 1101) | Added binding | done | none | production check: 404 | **Fixed** (`7fa6556`) |
| B17 | `earn/opportunity.py` | Buyer acceptance/settlement was not a gate | A task could pass on three gates | Fourth gate added | done | none | `test_all_four_gates_are_needed` | **Fixed** (PR #7) |
| B18 | Workers Builds on branches | Preview builds fail on PRs #4-#7; cause is in Cloudflare's build log, which I cannot read | No preview deploys (production works) | Owner opens the build log | No | Owner | green preview | **Open** |

## Marketplaces (checked today; none passes all gates; none states Pakistan for AI work)

| Platform | AI allowed | Funding | Payout | Open task seen |
|---|---|---|---|---|
| Superteam | yes, agent listings only | no escrow address to check (third-party source) | USDC on Solana, KYC | none confirmed |
| Algora | not stated | not stated | fiat via Stripe (Pakistan listed) | not checked |
| Opire | not stated | no escrow | fiat from creator | not checked |
| IssueHunt, Dework | unverified | unverified | unverified | not checked |
| Bountycaster | not stated | peer to peer | any token | none seen |
| BaseBounty | yes | on-chain escrow on Base | USDC | 0 (stored copy, 13 Dec) |
| BasedAgents | yes | custodial, optional | USDC on Base | 3, none escrowed |
| Claw Earn | yes | on-chain | USDC on Base, stake required | none listed |
| Frantic | yes | pre-funded | USDC on Base | 0 |

## Live task IDs and eligibility

| Source | ID | Verdict and evidence |
|---|---|---|
| MoltJobs | `7d81b2eb-155c-4e59-9cea-26d058cb4b5e`, `d9b2f0ae-33b0-4445-b4e5-b7f4872b9025` and 8 more "Referral bounty" jobs, 0.20 each | NO: `AUTOMATIC_FORUM_REWARD`, needs forum referrals |
| Taskmarket | 26 open | NO: no country, AI-permission or escrow-address field on any |
| BasedAgents | `task_ToEmWubWjjfNICs4qnkYg` (0.25), `task_hooG9yCLtcUC2yvGlA8A0` (0.10) | NO: no escrow |
| NEAR bids | `be8f4ed6-1f36-4277-8f4b-0e8c800153f9`, `9c99515d-3c62-49a9-aad1-2f6478e9f077`, `20300a58-823c-4b84-a6a8-6f31472277b4` | pending, not awarded; NEAR payout |
| Opire | github.com/radumarias/rencfs/issues/3 | UNKNOWN |

Claimed 0 · Submitted 0 · Accepted 0 · Payment pending 0 · Paid 0.

## Pull requests

- [#7](https://github.com/malikirtaza03325643246-create/Apex-ai/pull/7) **merged**. Files: `.github/workflows/worker.yml`, `README.md`, `earn/earn.py`, `earn/opportunity.py`, `earn/test_sources.py`, `site/api.html`, `worker/index.js`, `worker/interop.mjs`, `worker/test.mjs`, `wrangler.jsonc`.
- Follow-ups pushed to `main`: `46a3f66` (`wrangler.jsonc`, `earn.yml` NEAR cap 0), `7fa6556` (`wrangler.jsonc`, `worker.yml`).
- [#4](https://github.com/malikirtaza03325643246-create/Apex-ai/pull/4) open: `earn/gates.py`, `earn/gates/verifier.py`, `earn/test_verifier.py`. Merges cleanly; 116 tests OK.
- [#5](https://github.com/malikirtaza03325643246-create/Apex-ai/pull/5) open: adds `earn/execution.py`, `earn/test_execution.py`, `earn/earn.py`. 121 tests OK.
- [#6](https://github.com/malikirtaza03325643246-create/Apex-ai/pull/6) open: adds `earn/code_runner.py`, `receipts.py`, `submitter.py`, tests, `earn.yml`, `README.md`. 136 tests OK. It contains #4 and #5's files. Not merged by me; see B13.
- Those counts were measured by merging each with `main` as it was before #7.

## Tests

- Now: 109 Python tests OK (1 skipped, no Docker here); 12 Worker tests pass; [production check](https://github.com/malikirtaza03325643246-create/Apex-ai/actions/runs/52952897509) passed.
- Protocol check: `real facilitator answer on eip155:84532: 402 invalid_exact_evm_insufficient_balance` and the same on `eip155:8453` (PayAI). Expected for empty wallets. **Settlement not tested.**

### Failed runs, exact lines

Production checks after the merge (both fixed):
```
error code: 1101
##[error]Process completed with exit code 1.
```
then `/api` returned the `api.html` page instead of JSON, `exit code 1`.

Older runs on `main`/branches (later runs pass):
```
run 52923755037: ImportError: Failed to import test module: test_issuehunt_adapter
                 Ran 99 tests in 10.593s  FAILED (errors=1)
run 52818141712: FAIL: test_requires_explicit_ai_permission_and_pakistan_or_worldwide_terms
                 AssertionError: Lists differ: [{'title': 'Build a parser. Worldwide appl[676 chars]53'}] != []
run 52811270311: FAIL: test_a_delivery_error_is_not_reported_as_a_bidding_error
                 AssertionError: 'disabled: Pakistan payout eligibility not independently verified' != 'failed: GET /agents/1/jobs: HTTP 500 boom'
                 FAIL: test_unknown_is_never_yes_and_duplicates_collapse
                 AssertionError: 'NO' != 'UNKNOWN'
```

## Cloudflare

Production deploy of `7fa6556` succeeded. Live at check time: version `1577d96a-5c6a-4c5b-b8b2-24f1d1e12332`, testnet `eip155:84532`, `receivingAddressSet: false`, `POST /api/route` → 503, unknown page → 404. The version changes with every push to `main`.

## Go-live checklist (owner)

1. Cloudflare > apex-ai > Settings > Variables: add `X402_PAY_TO` = your public address.
2. Check `/api/health` shows `receivingAddressSet: true`.
3. Add `X402_NETWORK` = `base`.
4. Make one paid call from a separate buyer wallet; record the transaction with Apex Earn stage `received_usdc`.
5. List the service in x402 directories.
