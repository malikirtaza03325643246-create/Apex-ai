# Bounty-specific executor framework

Each bounty gets its own workflow and executor directory. The workflow must:
1. Load the exact task rules and eligibility.
2. Prepare only task-specific deliverables.
3. Validate evidence and deadline.
4. Stop on missing account access, wallet mismatch, unclear reward, deposits, or required signatures.
5. Never submit, sign, approve, or spend without a task-specific user confirmation.

## Current executor
- `myceli-christmas`: checks the X post URL, public image URL response/content type, and scene description.
- Workflow: `.github/workflows/myceli-christmas.yml`
- Executor: `executors/myceli-christmas/execute.py`

## Important boundary
A green preflight means only that the supplied evidence URLs are reachable and fields are present. It does NOT mean the bounty is submitted, accepted, or paid. Taskmarket submission still needs the correct authenticated worker account and supported wallet/signature flow. No secrets or private keys belong in GitHub files or workflow inputs.
