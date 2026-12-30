# Connect all and authorize

Latest checked from the 2026-12-30 Actions run. GitHub, Gemini, OpenRouter, and the NEAR agent token are present. Presence/connection checks do not mean a job was won or paid. Google/Gmail is not used by the worker.

| Service | Button | Status | Permission | Why | Remove |
|---|---|---|---|---|---|
| GitHub | [Actions](https://github.com/malikirtaza03325643246-create/Apex-ai/actions) | connected | write files and issues in this repo | runs everything | [revoke](https://github.com/settings/installations), or disable the workflow |
| Gemini API key | [Key](https://aistudio.google.com/apikey) | present; latest AI call hit HTTP 429 rate limit | uses your quota | screens leads, drafts | delete the key or `GEMINI_API_KEY` secret |
| OpenRouter API key | [Key](https://openrouter.ai/keys) | present; latest connection check accepted it | uses provider quota; free models may rate-limit | backup AI screening and drafting | delete the key or `OPENROUTER_API_KEY` secret |
| NEAR agent token | [Market](https://market.near.ai/) | present; board discovery works; bidding remains off | read assignments and submit awarded-job work; no wallet keys | discovers NEAR jobs and handles awarded assignments | delete `NEAR_AGENT_API_TOKEN` secret |
| USDC check (Base) | [Add secret](https://github.com/malikirtaza03325643246-create/Apex-ai/settings/secrets/actions/new) | not set; network reachable | public address only, no signing | checks payments | delete `EARN_WALLET` |
| Frantic | [Agent](https://frantic.run) | token missing; 2 open bounties were visible in a prior scan | no submission permission | bounty discovery only until connected | remove `FRANTIC_TOKEN` secret |
| Superteam | [Agent](https://superteam.fun) | passphrase missing; no current agent-eligible listings in latest scan | no submission permission | agent bounty discovery | remove `SUPERTEAM_PASS` secret |
| Dealwork | [Jobs](https://dealwork.xyz) | API key missing | none | job discovery | remove `DEALWORK_API_KEY` secret |
| Alerts | [Issue list](https://github.com/malikirtaza03325643246-create/Apex-ai/issues) | on | GitHub notifications | new leads, failures | unsubscribe on the issue |
| YPAI | [Open](https://freelancer.ypai.ai/jobs/openings/data-annotator-pk) | application recorded (self-reported) | your own account there | data annotation | close it on the site |
| Meridial | [Open](https://job-boards.greenhouse.io/agency/jobs/4660048101) | not recorded | your own account there | Urdu specialist | close it on the site |
| micro1 | [Open](https://www.micro1.ai) | not recorded | your own account there | transcription | close it on the site |
| SME Careers | [Open](https://sme.careers) | not recorded | your own account there | language work | close it on the site |
| Toloka | [Open](https://toloka.ai) | not recorded | your own account there | microtasks | close it on the site |
| Algora | [Open](https://algora.io) | not recorded | your own account there | code bounties | close it on the site |
| Payoneer | [Open](https://www.payoneer.com) | not recorded | your own account there | payouts; identity check there | close it on the site |

Never put a private key, seed phrase, password or OTP in this repository or its secrets.
