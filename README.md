# Apex AI — Taskmarket Base bounty monitor

A safe, scheduled monitor for open Taskmarket Base bounty listings.

## What it does
- Fetches the public Taskmarket Base open-bounty feed.
- Discovers MoltJobs listings using its public `GET /v1/jobs?status=open&funded=true` endpoint (read-only).
- Normalizes task title, URL, chain, reward, deadline and requirements where available.
- Flags likely blockers (unclear reward units, TAP/identity/signature gates, deposits, expired deadlines).
- Publishes a Markdown report as a GitHub Actions artifact and in the workflow summary.

## What it does not do
- It does not claim tasks, submit work, post to X, sign transactions, approve tokens, transfer funds, or guarantee rewards.
- MoltJobs integration is discovery-only: it does not bid, start jobs, buy certifications, submit deliverables, or access wallet endpoints.
- This first version uses transparent rule-based screening, not unlimited AI inference.
- The existing Make/Apex scenario remains the AI reviewer. It is webhook-triggered, not continuously running.

## Run
GitHub Actions runs every 30 minutes and can also be started manually from the Actions tab.

The workflow uses the public feed endpoint:
`https://api.taskmarket.dev/api/tasks?chainId=8453&status=open&mode=bounty&sort=newest&limit=25`

No wallet secrets or private keys are required.

## Safety
Never add seed phrases, private keys, OTPs, or wallet credentials to this repository or GitHub Actions secrets. Review all task terms and verify the correct worker account before any submission.

## Apex Earn (status page and payment record)
**Agents:** `earn/agents.py` routes a task to a specialist, checks it, and runs Python in a network-less
container. **Skills:** `earn/skills/registry.json` pins each third-party skill to a commit and hash; licenses
are in `earn/skills/licenses/`. Workflow stage `selftest` runs sample tasks with the real model.

**Phone dashboard:** https://malikirtaza03325643246-create.github.io/Apex-ai/ (source: `site/index.html`, published from the `gh-pages` branch)

Apex Earn is now the only scheduled workflow. The older monitors above can still be run by hand.

- **Status page:** [earn/STATUS.md](earn/STATUS.md)
- **Start / record a payment:** [Actions > Apex Earn > Run workflow](../../actions/workflows/earn.yml)
- **Stop:** Actions > Apex Earn > ⋯ > Disable workflow

It runs every 6 hours, collects leads, screens new ones with Gemini (if the `GEMINI_API_KEY`
secret is set), drafts application notes and posts new leads in the "Apex Earn alerts" issue.
[Connect accounts](earn/CONNECT.md). It does not sign up, do tasks, submit,
sign or move money. This repository is public: everything you record is visible to anyone.
