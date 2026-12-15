# Database design

Repository ownership is enforced through the user, repository and snapshot chain. The account role supports developer and administrator privileges. A repository owns immutable revision-and-branch snapshots. Each snapshot owns its files and outputs.

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : owns
    USERS ||--o{ REPOSITORIES : owns
    USERS ||--o{ AUDIT_LOGS : records
    REPOSITORIES ||--o{ REPOSITORY_SNAPSHOTS : versions
    REPOSITORIES ||--o{ COMMITS : records
    REPOSITORIES ||--o{ ANALYSIS_JOBS : queues
    REPOSITORY_SNAPSHOTS ||--o{ SOURCE_FILES : contains
    REPOSITORY_SNAPSHOTS ||--o{ SOFTWARE_COMPONENTS : identifies
    REPOSITORY_SNAPSHOTS ||--o{ DEPENDENCY_EDGES : links
    REPOSITORY_SNAPSHOTS ||--o{ IMPACT_ANALYSES : scopes
    REPOSITORY_SNAPSHOTS ||--o{ INCIDENTS : scopes
    REPOSITORY_SNAPSHOTS ||--o{ LOG_METADATA : accepts
    LOG_METADATA ||--o{ INCIDENT_EVENTS : groups
    REPOSITORY_SNAPSHOTS ||--o{ REPORTS : scopes
```

Unique constraints identify snapshots by repository, revision and branch, files by snapshot and path, and named symbols by snapshot and qualified name. Session refresh tokens are stored as hashes. The user preferences, redacted structured event fields and immutable analysis evidence use JSON payloads. Incident fingerprints are unique per snapshot. Versioned SQLAlchemy rows and database cascades support transactional cleanup when a repository or demo user expires.

The tool groups roles, preferences, impacted-component paths and incident-correlation details into the records that own them. Foreign keys and indexes cover resources that need independent ownership, lookup or cleanup.

## Email verification migration

Alembic revision `0003` adds `users.account_status` and nullable `users.email_verified_at`, plus the `pending_registrations`, `otp_deliveries` and `otp_locks` tables. An upgrade from `0002` preserves user IDs, roles, ownership and sessions. Existing rows receive `legacy` status and a null verification timestamp. There is no automatic mailbox verification. The existing unique `users.email` constraint protects normalized account inserts and pending records do not reserve an address. A verified registration atomically inserts one `active` user and consumes the challenge. The persistence and retention policies are documented in [authentication](authentication.md). Apply the reviewed migration before starting the new runtime.


Revision `0004` adds `password_recoveries` with indexed expiry and a nullable user reference. The migration preserves existing account state and ownership. It stores derived code, credential and grant digests. Reset changes the password and revokes sessions atomically. [Recovery data lifecycle](authentication.md)
