# Claude Code research integration

This repository now includes a **manual-only** Claude Code research workflow:
`.github/workflows/claude-global-research.yml`.

It is deliberately not scheduled, does not submit work, does not sign wallet transactions, and does not guarantee earnings. It produces a research report only.

## One-time connection needed

1. Open repository **Settings → Secrets and variables → Actions → New repository secret**.
2. Add either:
   - `ANTHROPIC_API_KEY` from the Anthropic Console (API usage is billed separately), or
   - `CLAUDE_CODE_OAUTH_TOKEN` generated through Claude Code's supported subscription setup (requires an eligible Claude plan).
3. Install the official Claude GitHub App on this repository if the action setup requests it.
4. Open **Actions → Claude Global Opportunity Research → Run workflow**.

Do not put a key, OAuth token, password, OTP, wallet seed phrase, or private key in a committed file or chat.

## Limits and costs

GitHub Actions is compute, not a free Claude subscription. Claude usage remains subject to the chosen API billing or subscription limits. This workflow does not bypass either provider's limits. It is manual-only to avoid unattended usage/costs.

Official setup: https://github.com/anthropics/claude-code-action/blob/main/docs/setup.md
