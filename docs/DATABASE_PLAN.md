# Database plan

## Recommendation

Use Supabase Postgres for the first hosted environment. Its current Free plan includes a 500 MB database, 5 GB egress, 1 GB file storage, and 50,000 monthly active users, but inactive free projects can pause after one week. [Supabase pricing](https://supabase.com/pricing)

Neon is a good database-only alternative: its current Free plan advertises 1 GB of Postgres storage per project and scale-to-zero. [Neon plans](https://neon.com/docs/introduction/plans)

For MailScope, Supabase is the better first choice because authentication, storage, Postgres, and row-level security can live in one project. Keep the backend as the only writer and use a service-role key only on the server. Never put `SUPABASE_SERVICE_ROLE_KEY` in frontend code.

## Migration path

1. Create a free Supabase project.
2. Run `db/schema.sql` in the SQL editor.
3. Add the server-side database URL and secret to the local environment.
4. Implement a repository interface with `JsonRepository` for local fallback and `PostgresRepository` for hosted mode.
5. Keep the local JSON store as a development fallback until hosted writes and reads pass the integration tests.
6. Add authentication and row-level security before storing customer investigations.

## Environment contract

```env
MAILSCOPE_STORAGE=json
DATABASE_URL=postgresql://...
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_ROLE_KEY=server-only-secret
```

The app now supports `MAILSCOPE_STORAGE=supabase` through Supabase's REST Data API, using the server-only service-role key. Without that key it safely remains on `MAILSCOPE_STORAGE=json`; the HTTP contract is unchanged.

