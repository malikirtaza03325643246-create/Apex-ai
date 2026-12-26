# Connect all and authorize

Only GitHub and Gemini are connected to the system. The other sites have no connection here: register on each yourself. Google/Gmail access is not used.

| Service | Button | Status | Permission | Why | Remove |
|---|---|---|---|---|---|
| GitHub | [Actions](https://github.com/malikirtaza03325643246-create/Apex-ai/actions) | connected | write files and issues in this repo | runs everything | [revoke](https://github.com/settings/installations), or disable the workflow |
| Gemini API key | [Key](https://aistudio.google.com/apikey) | ok, reviewed 1  gemini-3.6-flash  | uses your quota | screens leads, drafts | delete the key or `GEMINI_API_KEY` secret |
| USDC check (Base) | [Add secret](https://github.com/malikirtaza03325643246-create/Apex-ai/settings/secrets/actions/new) | not set; network reachable | public address only, no signing | checks payments | delete `EARN_WALLET` |
| Alerts | [Issue list](https://github.com/malikirtaza03325643246-create/Apex-ai/issues) | on | GitHub notifications | new leads, failures | unsubscribe on the issue |
| YPAI | [Open](https://freelancer.ypai.ai/jobs/openings/data-annotator-pk) | application recorded (self-reported) | your own account there | data annotation | close it on the site |
| Meridial | [Open](https://job-boards.greenhouse.io/agency/jobs/4660048101) | not recorded | your own account there | Urdu specialist | close it on the site |
| micro1 | [Open](https://www.micro1.ai) | not recorded | your own account there | transcription | close it on the site |
| SME Careers | [Open](https://sme.careers) | not recorded | your own account there | language work | close it on the site |
| Toloka | [Open](https://toloka.ai) | not recorded | your own account there | microtasks | close it on the site |
| Algora | [Open](https://algora.io) | not recorded | your own account there | code bounties | close it on the site |
| Payoneer | [Open](https://www.payoneer.com) | not recorded | your own account there | payouts; identity check there | close it on the site |

Never put a private key, seed phrase, password or OTP in this repository or its secrets.
