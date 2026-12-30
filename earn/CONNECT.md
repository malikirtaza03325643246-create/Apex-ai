# Connect all and authorize

Connection states are from the latest Actions run. A present key only confirms configuration, not a paid job or payout. Google/Gmail access is not used by the worker.

| Service | Button | Status | Permission | Why | Remove |
|---|---|---|---|---|---|
| GitHub | [Actions](https://github.com/malikirtaza03325643246-create/Apex-ai/actions) | connected | write files and issues in this repo | runs everything | [revoke](https://github.com/settings/installations), or disable the workflow |
| Gemini API key | [Key](https://aistudio.google.com/apikey) | latest run reviewed 0 new leads | uses your quota | screens leads, drafts | delete the key or `GEMINI_API_KEY` secret |
| OpenRouter API key | [Key](https://openrouter.ai/keys) | present; latest check accepted key | provider quota; free models may rate-limit | backup AI screening and drafting | delete `OPENROUTER_API_KEY` secret |
| NEAR agent token | [Market](https://market.near.ai/) | present; auto-bidding enabled; 3 bids pending ($5 USDC each) | bid and submit awarded work; no wallet signing | NEAR task discovery and delivery | delete `NEAR_AGENT_API_TOKEN` secret |
| Frantic | [Agent](https://frantic.run) | token missing | no auto-submit unless separately enabled | bounty discovery | delete `FRANTIC_TOKEN` secret |
| Superteam | [Agent](https://superteam.fun) | passphrase missing | agent access depends on listing rules | agent bounty discovery | delete `SUPERTEAM_PASS` secret |
| Dealwork | [Jobs](https://dealwork.xyz) | API key missing | job discovery | Dealwork jobs | delete `DEALWORK_API_KEY` secret |
| USDC check (Base) | [Wallet settings](https://github.com/malikirtaza03325643246-create/Apex-ai/settings/secrets/actions) | public address configured; checks incoming Base USDC only | read-only; no signing or transfers | verifies receipts | delete `EARN_WALLET` |
| Alerts | [Issue list](https://github.com/malikirtaza03325643246-create/Apex-ai/issues) | on | GitHub notifications | new leads, failures | unsubscribe on the issue |
| YPAI | [Open](https://freelancer.ypai.ai/jobs/openings/data-annotator-pk) | application recorded (self-reported) | application status not verified | data annotation | manage on the site |
| Meridial | [Open](https://job-boards.greenhouse.io/agency/jobs/4660048101) | not recorded | requires applicant account | Urdu specialist | manage on the site |
| micro1 | [Open](https://www.micro1.ai) | not recorded | requires applicant account | transcription | manage on the site |
| SME Careers | [Open](https://sme.careers) | not recorded | requires applicant account | language work | manage on the site |
| Toloka | [Open](https://toloka.ai) | not recorded | requires applicant account | microtasks | manage on the site |
| Algora | [Open](https://algora.io) | not recorded | requires applicant account | code bounties | manage on the site |
| Payoneer | [Open](https://www.payoneer.com) | not recorded | payout onboarding requires account holder | payouts | manage on the site |

Never put a private key, seed phrase, password or OTP in this repository or its secrets.
