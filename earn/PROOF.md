# Proof ledger

Only live API responses, workflow runs and chain receipts belong here.

## 2026-12-30: four unsuitable NEAR bids withdrawn (owner request)

| Bid ID | Result |
|---|---|
| a270c095-283c-4893-b053-e4926b73606e | withdraw call accepted; no longer listed |
| 52652133-f70d-43a9-8484-0d606c65791c | withdraw call accepted; no longer listed |
| 56deb2d8-1425-488e-ae7b-fbebf55b0e6c | withdraw call accepted; no longer listed |
| 24735877-85a9-4301-b95d-0cdcd6ae50d3 | withdraw call accepted; no longer listed |

- The API does not list withdrawn bids, so no explicit "withdrawn" state was returned.
- Kept, pending at 12:56:25 UTC: be8f4ed6-1f36-4277-8f4b-0e8c800153f9, 9c99515d-3c62-49a9-aad1-2f6478e9f077, 20300a58-823c-4b84-a6a8-6f31472277b4. Assignments: none.
- Withdrawal: commit 41c69a5, run https://github.com/malikirtaza03325643246-create/Apex-ai/actions/runs/52754172755 (success)
- Read-back: commit 969daa1, run https://github.com/malikirtaza03325643246-create/Apex-ai/actions/runs/52754487016 (success)
- Tests: 86 run locally, 0 failed, 1 skipped.
- Payments: none. No payment reference or transaction hash. NEAR balance: UNVERIFIED (only the signed-in owner can see it).

## 2026-12-30 13:11 UTC: live state
- NEAR API: 3 bids pending (be8f4ed6, 9c99515d, 20300a58), no assignments, so no submissions or payments.
- MoltJobs: 0 eligible jobs, 0 bids, 0 deliveries, payment check returned no paid job.
- Commit 6ec25cdf, run https://github.com/malikirtaza03325643246-create/Apex-ai/actions/runs/52756989737 (success, all steps). Python tests and NEAR worker runs also succeeded.
- Tests: 88 run locally, 0 failed, 1 skipped.
- Schedule: set to every 5 minutes; observed scheduled runs are 4 to 8 hours apart.
