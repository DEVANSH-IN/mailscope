# MailScope clean-room product handoff

This document turns the publicly observable behavior of BehindTheEmail into an implementation brief for an open-source developer. It is a behavioral specification, not a copy of source code, private datasets, trademarks, visual assets, or fabricated records.

## Observable product contract

### Primary flow

1. A visitor enters an email address.
2. The product explains that the lookup is silent and asks for an authorized/legitimate use confirmation.
3. The system runs independent public-source adapters live and shows progress as adapters finish.
4. Each adapter returns one of `found`, `not_found`, `unavailable`, or `error`, with a retrieval time and source URL.
5. The UI groups observations into a profile only when the association method is explicit; it must never claim that a public match proves a person's identity.
6. The user can inspect source-level evidence and export a report.

The reference product publicly presents social/work accounts, photos, work history, breach/exposure indicators, supported services, a silent-search promise, bulk search, CSV/XLSX/PDF exports, and API access. These are product capabilities to model independently—not evidence that every displayed sample record is real. [Reference behavior](https://behindtheemail.com/).

## Capability backlog

### P0 — safe core

- Email normalization and validation.
- Authorization confirmation and acceptable-use notice.
- Adapter interface: `check(email) -> observations[]`.
- DNS/domain, Gravatar, GitHub public commit, and RDAP adapters.
- Parallel execution, partial results, retries, timeout, and source health.
- Evidence ledger: source, URL, method, timestamp, confidence, raw-safe summary.
- Search history, CSV export, API endpoint, rate limit, audit log.
- Delete/export-my-data controls and retention setting.

### P1 — parity features

- Provider adapters for user-authorized or licensed APIs only.
- Profile-card projection from corroborated observations.
- Bulk CSV upload with per-row status and downloadable CSV/XLSX.
- PDF report generation with a methodology and limitations section.
- Authenticated workspaces, organization isolation, roles, API keys, and usage metering.
- Streaming progress over Server-Sent Events or WebSocket.

### P2 — production hardening

- Queue-backed jobs for slow providers.
- Provider circuit breakers and cache with source-specific TTLs.
- Abuse prevention, consent records, legal review, privacy policy, and appeal/removal workflow.
- Observability: structured logs, metrics, traces, provider error budgets, and incident runbooks.

## Suggested API contract

```text
POST /v1/investigations
GET  /v1/investigations/:id
GET  /v1/investigations/:id/evidence
GET  /v1/investigations/:id/sources
GET  /v1/investigations/:id/report.csv
POST /v1/bulk/investigations
GET  /v1/jobs/:id/events        # SSE progress
DELETE /v1/investigations/:id
```

Request example:

```json
{"email":"person@example.com","sources":["dns","gravatar","github","rdap"],"authorized":true}
```

Every result should include `status`, `created_at`, `completed_at`, `source_runs`, `evidence`, `metrics`, and a notice that public correlation is not identity proof.

## Adapter rules for an open-source implementation

- Do not scrape a service where its terms prohibit it.
- Prefer official APIs, public records, or user-authorized OAuth.
- Never test passwords, send verification emails, bypass access controls, or query private data.
- Do not store raw breach passwords, access tokens, recovery codes, or sensitive personal data.
- Keep each provider adapter isolated so it can be disabled without taking down the search.
- Store provenance and confidence with every observation.

## Acceptance criteria

- A failed provider does not fail the entire investigation.
- The UI distinguishes `not_found` from `unavailable`.
- A report can be reproduced from persisted source runs and timestamps.
- A user can delete an investigation and its evidence.
- Tests cover normalization, authorization, provider timeout, partial results, exports, and access control.
- Desktop and mobile layouts pass keyboard/focus and empty/error/loading-state checks.

