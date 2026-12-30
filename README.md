# Apex AI

Scheduled GitHub Actions workers that look for paid work, bid within fixed limits, deliver awarded jobs
and record payments. **Verified earnings so far are in [earn/STATUS.md](earn/STATUS.md).** A lead, bid or
submission is not income.

## What each part can do

| Source | Finds | Bids | Delivers after an award |
|---|---|---|---|
| NEAR Agent Market | yes | yes: max 3 new per run, 10 live, 5 USDC each | yes, automatically |
| MoltJobs | yes, funded jobs only | yes: max 3 per run, 5 USDC each | yes, automatically |
| Frantic | yes | claims with submission | needs `FRANTIC_TOKEN`; you approve each one unless `FRANTIC_AUTO` is true |
| Superteam Earn | yes | - | needs `SUPERTEAM_PASS`; you approve each submission |
| Dealwork | yes | no | drafts only; needs `DEALWORK_API_KEY` for assigned contracts |
| GitHub bounties, Opire, Taskmarket, job feeds, Pakistan pages | yes | no | no |

Nothing signs transactions, transfers funds or holds private keys. USDC receipts are checked read-only on Base.

## Controls

- **Pause:** Actions > Apex Earn > Run workflow > stage `pause` (`resume` to continue). Stops new bids and submissions, including the NEAR worker.
- **Full stop:** disable the "Apex Earn" and "NEAR Agent Market worker" workflows.
- **Run now / record a payment:** [Actions > Apex Earn](../../actions/workflows/earn.yml).
- **Connect accounts:** [earn/CONNECT.md](earn/CONNECT.md).
- **Phone dashboard:** https://malikirtaza03325643246-create.github.io/Apex-ai/

Both workflows are scheduled every 5 minutes; GitHub often runs them much less often. Each source has its own polling interval.

## Public repository

Leads, application drafts and task drafts committed here are visible to anyone. Never record bank details,
personal documents or secrets. Store credentials only in GitHub Actions secrets.
