# MailScope local MVP

MailScope is an evidence-first email intelligence demo. It performs transparent public-source checks for DNS resolution, Gravatar, GitHub public commit observations, and RDAP. It never treats correlation as identity proof.

## Run locally

Requires Python 3.9+.

```bash
./scripts/start-local.sh
```

Open [http://localhost:3000](http://localhost:3000). The API is at [http://localhost:8000](http://localhost:8000), health is [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health), and the API summary is [http://localhost:8000/docs](http://localhost:8000/docs).

Stop with `./scripts/stop-local.sh`.

## Scope and limitations

This first runnable slice is intentionally dependency-light because the repository was empty and npm/FastAPI were not installed in the environment. Results are stored in memory and reset when the API stops. External providers can return no-result or unavailable states. Production work should add FastAPI, SQLAlchemy/PostgreSQL, Supabase Auth, Redis/RQ, provider keys, migrations, authorization, PDF/CSV reports, and a full test suite before handling real customer data.
