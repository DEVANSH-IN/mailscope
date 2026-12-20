# MailScope product parity

MailScope is implementing the public product pattern of BehindTheEmail as an independent clean-room product: email search, live source checks, source-attributed findings, profile cards, history, and CSV/PDF reporting. We do not copy its branding, proprietary implementation, private datasets, or fabricated identity records.

## Current local build

- Search form with authorization confirmation
- GitHub public commit observations
- Gravatar lookup
- DNS resolution and domain health
- RDAP lookup
- Per-source status, retrieval time, confidence, and provenance
- Persistent investigation history in the local JSON store
- Workspace navigation for overview, history, evidence, reports, API access, and settings
- Responsive visual system with explicit loading/error/empty states
- Parallel source execution with aggregate stats and usage tracking
- CSV report export at `/api/v1/investigations/{id}/report.csv`
- Optional GitHub token readiness endpoint at `/api/v1/integrations/github`

## Next parity milestones

1. Streaming progress and cancellable background jobs.
2. Persistent PostgreSQL history and organization isolation.
3. Authenticated GitHub owner flow using an OAuth app or a user-supplied token.
4. Public profile cards with explicit association methods.
5. PDF reports, bulk search, usage limits, and audit logs.
6. Provider adapters for licensed public search and authorized breach notifications.
