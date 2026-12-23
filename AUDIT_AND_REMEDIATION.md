# Apex full limits audit and remediation plan
Date: 2026-12-23

## Verified current architecture
- GitHub repository: malikirtaza03325643246-create/Apex-ai
- Existing GitHub Actions workflow: scheduled every 30 minutes plus manual dispatch.
- Workflow is code-present but its first completed run has NOT been verified.
- The Make scenario (ID 9336997) is active, has no incomplete executions, and is webhook-triggered (not scheduled/polling).
- Make flow is webhook -> Base Taskmarket feed HTTP request -> one local AI agent module -> webhook response.
- The AI module uses one model invocation with four reviewer perspectives. These are not four independent parallel agents.
- Recent Make run history includes successful runs, two warnings with no module reporting an error, and an older missing-llmModel configuration error.
- The two latest warning runs each consumed about 54 Make credits, took about 30-33 seconds and ran all four modules without a module-level error. The precise warning payload was not exposed by the inspect result.

## Limits and blockers
1. No unlimited AI: Copilot Free has limited AI-credit/chat/agent allowance and 2,000 code completions per month. Auto model selection only on Free/Student. AI credit use varies by model and agent complexity.
2. Codespaces Free personal account: 120 core-hours and 15 GB-month storage per month. It is metered, not an always-on free server. Stop/delete idle codespaces.
3. GitHub Actions: standard GitHub-hosted runners are free for public repositories; private GitHub Free includes 2,000 minutes/month and 500 MB artifact storage. Public repo workflows still have GitHub concurrency/usage/abuse limits. Keep jobs short and artifacts small.
4. Make Free pricing page lists 1,000 credits/month, 15-minute minimum scheduled interval, and 2 active scenarios. The current scenario is webhook-triggered, so it does not poll by itself. Recent observed executions used ~31-58 credits each; at that observed rate 1,000 credits supports only about 17-32 runs before other usage, and exact remaining balance is not visible here.
5. Taskmarket earning is not guaranteed: bounty submission requires a live open window, deliverables, a valid worker account and wallet signature. On bounty/benchmark tasks, first 5 submissions per worker/task are free only while total submissions on that task remain under 50; after that each costs 0.001 payment token; hard cap 100 submissions per worker/task.
6. Taskmarket agent/worker access and account identity must be verified. A prior browser session showed a worker wallet different from the user's stated Base wallet. Never submit using an unverified/requester account.
7. Taskmarket wallet signatures are user-controlled. No seed phrase/private key/OTP should be requested or stored. Never sign an unknown transaction, spend, token approval, deposit or transfer.
8. Current Myceli Christmas task: user has X post and public image URL (1672x941) and one-line scene description. Task instructions call for these three items; screenshot is not a required item. Submission UI previously required an uploaded file; a URL alone did not enable Submit. A broad content reuse licence is stated in task terms; user must explicitly accept before submission. Do not submit until file upload, correct worker account, and licence acceptance are confirmed.
9. The current Make scenario is webhook-only; GitHub Actions is the actual 30-minute polling path. Neither path currently performs task completion, submission, acceptance or payout.

## Remediation / implementation plan
Priority 0 — preserve funds and account safety:
- No deposits, bonds, purchases, token approvals, transfers or unknown signatures.
- Verify worker account/wallet against the user's intended account before any task write.
- Never store secrets in GitHub, Make prompts, logs or repository files.

Priority 1 — reliable low-cost discovery:
- Use the public GitHub Actions workflow as the 30-minute scheduled read-only feed monitor.
- Keep feed polling deterministic and rule-based; do not spend AI credits on every raw listing.
- Deduplicate tasks by task ID, record seen IDs, deadline, reward denomination and task status.
- Run AI review only on newly seen or materially changed candidates; batch candidates into one call.
- Keep artifact retention short and reports small.
- Verify the first workflow run manually in the GitHub Actions tab before claiming the schedule works.

Priority 2 — multi-reviewer pipeline without pretending unlimited compute:
- Implement four independent logical scoring passes: eligibility/rules, effort/reward/deadline, deliverables/proof, and account/submission/wallet readiness.
- Use deterministic code for first-pass filtering; use one AI call only for the short-list.
- Each candidate must receive EASY / CONDITIONAL / SKIP, score, exact URL, reward and confirmed denomination, deadline, estimated effort, required deliverables, account requirements, wallet/signature requirements, proof state and next action.
- Continue after one candidate fails. Never halt the entire batch because one task is bad.

Priority 3 — completion and payout verification:
- Prepare files/drafts locally or in the repo, but do not claim completion until the task page confirms submission.
- Track candidate -> draft-ready -> proof-ready -> submitted -> accepted -> paid as separate states.
- Count money only after accepted/paid status and verify wallet receipt on the correct chain.
- Prefer easy tasks with clear deliverables and no identity gate, no upfront spend, no subjective/large scope, and a reasonable reward/time ratio.

Priority 4 — alternative free/low-cost capacity:
- Prefer GitHub Actions on the public repo for short scheduled Python jobs; do not keep Codespaces running 24/7.
- Use Copilot Free only as an interactive coding helper within its allowance, not as an unattended production model API.
- Keep Make as event-driven orchestration/notifications, not as the high-frequency polling engine.
- Add other AI providers only when their free tier and API terms are verified; never bypass rate limits with multiple accounts or credential sharing.
- No tool can promise unlimited inference or guaranteed earnings.

## Current status
- GitHub monitor code and workflow files are committed.
- GitHub Actions first run: UNVERIFIED.
- Make scenario: ACTIVE but webhook-triggered, not continuous.
- Make AI reviewer: one module, four reviewer perspectives, not four independent agents.
- Taskmarket submission: NOT submitted.
- Taskmarket acceptance/payment: NOT confirmed.
- Earnings verified from this workflow: $0.
