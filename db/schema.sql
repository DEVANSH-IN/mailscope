-- MailScope hosted Postgres baseline.
-- Run this only in a new project after reviewing retention and privacy requirements.

create extension if not exists pgcrypto;

create table if not exists investigations (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid,
  email text not null,
  normalized_email text not null,
  domain text not null,
  status text not null check (status in ('queued','running','complete','partial','error')),
  authorized boolean not null default false,
  metrics jsonb not null default '{}'::jsonb,
  notice text not null,
  created_at timestamptz not null default now(),
  completed_at timestamptz,
  deleted_at timestamptz
);

create index if not exists investigations_workspace_created_idx
  on investigations (workspace_id, created_at desc);
create index if not exists investigations_normalized_email_idx
  on investigations (normalized_email);

create table if not exists source_runs (
  id uuid primary key default gen_random_uuid(),
  investigation_id uuid not null references investigations(id) on delete cascade,
  source_key text not null,
  source_name text not null,
  category text not null,
  status text not null,
  duration_ms integer,
  retrieved_at timestamptz not null default now(),
  summary jsonb not null default '{}'::jsonb
);

create index if not exists source_runs_investigation_idx
  on source_runs (investigation_id, retrieved_at);

create table if not exists evidence (
  id uuid primary key default gen_random_uuid(),
  investigation_id uuid not null references investigations(id) on delete cascade,
  source_run_id uuid references source_runs(id) on delete set null,
  evidence_type text not null,
  value text not null,
  source_url text,
  confidence text not null check (confidence in ('high','medium','low','none')),
  association_method text not null,
  retrieved_at timestamptz not null default now()
);

create index if not exists evidence_investigation_idx
  on evidence (investigation_id, retrieved_at);

create table if not exists audit_events (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid,
  actor_id uuid,
  action text not null,
  investigation_id uuid references investigations(id) on delete set null,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
