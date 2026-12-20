# MailScope local MVP

MailScope is an evidence-first email intelligence workspace. It performs transparent public-source checks for DNS resolution, Gravatar, GitHub public commit observations, and RDAP. It never treats correlation as identity proof.

## Run locally

Requires Python 3.9+.

```bash
./scripts/start-local.sh
```

Open [http://localhost:3000](http://localhost:3000). The API is at [http://localhost:8000](http://localhost:8000), health is [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health), and the API summary is [http://localhost:8000/docs](http://localhost:8000/docs).

Stop with `./scripts/stop-local.sh`.

## Developer handoff

See [the clean-room reverse-engineering handoff](docs/REVERSE_ENGINEERING_HANDOFF.md) for the observable product contract, capability backlog, API shape, adapter safety rules, and acceptance criteria. See [the database plan](docs/DATABASE_PLAN.md) and [the Postgres schema](db/schema.sql) for the hosted migration path.

The provider expansion plan is documented in [docs/PROVIDER_ROADMAP.md](docs/PROVIDER_ROADMAP.md). `GET /api/v1/providers` exposes which sources are public-ready, owner-authorized, or waiting on a licensed provider.

MailScope includes an optional no-key XposedOrNot breach adapter for development and low-volume testing. Respect its public rate limits and attribute the source in user-facing reports.

## Included in this local build

- Polished workspace UI with Overview, Investigations, Evidence explorer, Reports, API access, and Settings views.
- Persistent JSON investigation history under `work/data/`.
- Parallel provider execution with per-source status, timing, retrieval timestamp, confidence, and provenance.
- CSV report export and JSON endpoints for investigations, evidence, source runs, stats, usage, and health.
- Responsive desktop/mobile layout and an explicit authorization confirmation before a search.

## Scope and limitations

This is a dependency-light local MVP because the repository was empty and npm/FastAPI were not installed in the environment. External providers can return no-result or unavailable states. Production work should add FastAPI, SQLAlchemy/PostgreSQL, Supabase Auth, Redis/RQ, provider keys, migrations, organization-level authorization, PDF reports, background jobs, rate limiting, and a full automated test suite before handling real customer data.
