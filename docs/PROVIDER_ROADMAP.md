# MailScope provider roadmap

## What the reference result is showing

The public demo groups results into profile pictures, dates, names, locations, account presence, usernames, links, and service-specific cards. It also labels some fields as hidden on free searches. This is a product-level result model, not proof that a single public email lookup can legally or reliably retrieve every field.

## Three integration classes

### 1. Public adapters — implement now

- DNS / MX / SPF / DMARC: domain and mail posture.
- RDAP: domain registration metadata.
- Gravatar: public profile/avatar if the hash is published.
- GitHub public commit observations: only commits that publicly expose the searched email.
- GitHub owner-authorized profile: a verified email match through a user-supplied token.
- XposedOrNot: free public breach lookup with attribution and provider rate limits.

### 2. Owner-authorized connectors — implement with OAuth

These can return strong information for the person who signs into MailScope, but they cannot be used to inspect arbitrary people:

- Google OAuth: the signed-in user’s basic profile, avatar, and consented Google APIs.
- Microsoft Graph OAuth: the signed-in user’s profile and consented work identity.
- GitHub OAuth: the signed-in user’s profile, verified emails, repositories, and activity.

### 3. Licensed or partner enrichment — requires a provider contract/key

These are the likely path to broad service coverage such as LinkedIn, Adobe, work tools, breach/exposure records, and account-presence databases. Each provider must be reviewed for terms, lawful purpose, retention, and removal requests. MailScope must not scrape login/recovery flows or test whether an arbitrary email is registered.

## Search pipeline

```text
email
  -> normalize and consent
  -> run public adapters in parallel
  -> run only connectors authorized for this workspace
  -> normalize observations into a common schema
  -> deduplicate by source + canonical value
  -> score confidence by association method
  -> render profile groups and source ledger
  -> persist raw-safe summaries, provenance, and retention metadata
```

## Common observation schema

```json
{
  "kind": "name|username|photo|location|link|date|account|breach",
  "value": "public value",
  "source": "github",
  "source_url": "https://...",
  "association": "verified_owner_email|public_commit_email|public_hash|domain_observation",
  "confidence": "high|medium|low",
  "retrieved_at": "2026-12-20T00:00:00Z",
  "visibility": "public|authorized|licensed"
}
```

## What is missing for BehindTheEmail-level breadth

1. Google and Microsoft OAuth provider configuration.
2. GitHub token/OAuth for owner-authorized profile data.
3. A licensed enrichment provider for broad account-presence and work-service data.
4. A breach provider key and a policy that stores only safe metadata, never passwords.
5. Background jobs, provider retries, caching, rate limits, and streaming progress.
6. Workspace authorization, deletion/claim flow, audit logs, and retention controls.

## Non-goals

MailScope will not access a user’s Chrome tab history, Gmail inbox, private account data, recovery endpoints, passwords, verification codes, or hidden service membership. A Google login authenticates the MailScope user; it does not authorize discovery about arbitrary email addresses.

