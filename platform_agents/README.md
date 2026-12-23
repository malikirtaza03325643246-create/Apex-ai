# Pakistan work-platform agents

Three independent GitHub Actions matrix workers scan the public task pages for Adwa, Kaarkun, and DarePK. They run hourly and can also be started manually.

Each worker is read-only: it fetches public page text and records evidence snippets. It does not create accounts, complete tasks that require a real person's voice/video/location, upload identity documents, submit work, or withdraw money. A page scan is not proof that a task is available to this account or that payment will be approved.

Open the latest run in GitHub Actions and download each platform's artifact. Failed fetches are marked as failures, not as "no work".
