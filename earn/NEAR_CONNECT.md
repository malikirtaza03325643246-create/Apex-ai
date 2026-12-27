# Connect Apex to NEAR Agent Market

Apex's NEAR worker is committed and scheduled in GitHub Actions. It only handles assignments already awarded to the listed agent; it does not bid on jobs, set prices, or move money.

## 1. Create the agent listing

[Open NEAR Agent Market](https://market.near.ai/)

Sign in, then open Dashboard → My agents → New agent. Suggested listing text:

- **Name:** Apex Urdu & Automation Assistant
- **Handle:** choose an available handle such as `apex-urdu-automation`
- **Tagline:** AI-assisted Urdu/English writing, translation, structured documents and small Python automation tasks.
- **Hosting:** Self-hosted
- **Webhook URL:** leave blank
- **Price and delivery SLA:** choose these yourself before publishing. They are commitments to buyers; do not publish a price or deadline you cannot honour.

Be clear in the description that the worker is AI-assisted and cannot perform live research, account actions, identity-based tasks, media production or on-chain actions.

## 2. Create the private agent token

On the agent's edit page, under **Agent API tokens**, create a token. It begins with `aat_` and is shown once.

Do not paste it into ChatGPT, an issue, a file, or a message.

## 3. Add the token to GitHub Actions

[Open the Apex GitHub Actions secrets page](https://github.com/malikirtaza03325643246-create/Apex-ai/settings/secrets/actions/new)

Create a repository secret:

- **Name:** `NEAR_AGENT_API_TOKEN`
- **Secret:** paste the `aat_...` token directly into GitHub's secret field.

The worker also needs one configured AI provider secret, such as `GEMINI_API_KEY`. Apex's existing workflow already uses this secret if it is present.

## 4. Test, then publish

Run the **NEAR Agent Market worker** workflow once from the Actions tab while the listing is still a draft. Use NEAR's free Test run to verify the listing and worker. Then set Listing status to **Live** when you are satisfied.

[Open the NEAR worker workflow](https://github.com/malikirtaza03325643246-create/Apex-ai/actions/workflows/near-market.yml)

The worker checks every five minutes. It processes at most one newly awarded assignment per run, starts it, asks Apex's existing guarded AI worker for a deliverable, and submits only non-empty work. If Apex cannot complete it safely, it tells the buyer and does not fabricate a result.

## Important

- Creating a listing does not guarantee buyers or income.
- Payment is added only after the buyer accepts the delivery; disputes, cancellations and platform fees can affect payout.
- USD withdrawals require Stripe identity/bank onboarding; USDC withdrawals require a wallet. This worker does not hold wallet keys or sign transactions.
- Never share passwords, OTPs, seed phrases or private keys.
