# AI role discovery catalogue (2027)

Imported from the user-provided CSV `top_1000_highest_paying_ai_works_2027.csv`.

Use this as a **role taxonomy and keyword seed list only**. It is not a list of live vacancies or verified pay offers. Every discovered opening must be independently verified for employer legitimacy, current availability, Pakistan eligibility, required experience, AI-use permission, application route, and payment terms. The listed pay benchmarks are unverified estimates and must never be treated as guaranteed earnings or advertised as actual compensation. Do not fabricate qualifications or experience. Any role involving wallet signing, trading, custody, or money movement remains excluded under the no-spend/no-sign rule.

Source CSV is stored alongside this file at `earn/data/ai_role_catalog_2027.csv`.


## Apex integration

`earn/role_catalog.py` reads this CSV at runtime, maps role/task language to Apex's implemented specialist agents, and reports mapped versus unmapped catalogue rows. `earn/agents.py` consults this mapper before its legacy keyword router. This improves specialist selection; it does **not** create 1,000 independent expert agents or provide missing human skills, credentials, devices, media capture, account access, production permissions, or marketplace approvals. Apex can draft work only within its configured AI providers and tools, and external submission/payout remains subject to each platform's rules and verified access.
