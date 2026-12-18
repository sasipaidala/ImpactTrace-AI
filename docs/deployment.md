# Deploy ImpactTrace AI on free hosting

## Maintain the live submission release

The live submission uses [Cloudflare Pages](https://impacttrace-ai.pages.dev/), [Render](https://impacttrace-ai.onrender.com/) and Neon PostgreSQL. Use the production branch `enhancement/intelligence-closure` and recorded release commit `35dc7623914785554e7ad95710da0f847a23865e` when recovering the schema-`0005` release. The documentation branch records verification separately from the application release.

1. Use the existing services and confirm their Free capacity in the provider dashboards. Use the existing encrypted Render and Pages settings and the pooled Neon runtime connection with TLS. Keep the production and staging proxy secrets and databases separate.
2. For a compatible redeployment, verify CI for the selected SHA and confirm the database revision and recovery point first. Deploy the matching backend commit through Render and wait for [readiness](https://impacttrace-ai.onrender.com/ready). Deploy the matching frontend commit through Pages and recheck the public demo, anonymous same-origin 401 and direct API 403.
3. For a schema change, obtain separate production database approval, verify the direct owner connection with certificate validation and verify the recovery plan. Coordinate the migration with the matching approved backend release. Keep Gemini disabled until the hosted eligibility, configuration and provider gates pass.
4. Roll back frontend and backend together to a known-good pair compatible with the current database. Verify recovery on an isolated Neon branch before any separately authorized production restore.

Render Free services can sleep after idle periods and lose local files on restart. Persistent state belongs in Neon. A cold API request may take tens of seconds. Avoid keeping the service awake with automated traffic. [Render Free limits](https://render.com/docs/free) · [Cloudflare Pages limits](https://developers.cloudflare.com/pages/platform/limits/)

The deployment candidate uses Cloudflare Pages and Pages Functions, one Render FastAPI worker and Neon PostgreSQL. The landing page and bounded demo are public, and workspace access requires an account or isolated demo session. See the [release checklist](release-checklist.md) for approvals and verification.

## Release and account capacity

Confirm Free capacity in the signed-in Render, Cloudflare, Neon and GitHub dashboards before provisioning. The existing Neon endpoint configuration indicates AWS Singapore, and the Blueprint selects Render Singapore. Keep both providers’ automatic production deployments disabled. Deploy the same reviewed commit manually after both GitHub Actions jobs pass. This remains the release gate if the GitHub plan lacks required checks for a private repository.

[Render regions](https://render.com/docs/regions) · [Render Free](https://render.com/docs/free) · [Pages limits](https://developers.cloudflare.com/pages/platform/limits/) · [Neon plans](https://neon.com/docs/introduction/plans) · [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)

## Neon

Prefer a fresh, isolated database on Free capacity if available. A child branch can copy private records from its parent. Confirm the approved branch and database, current storage and compute quotas, and the restore window. Preserve existing Phase 8 data.

| Connection | Scope |
| --- | --- |
| Render runtime | Pooled URL for an app-only login. Grant connection, schema usage, CRUD on the 15 application tables and SELECT on the Alembic version table. Verify effective privileges, including PUBLIC grants and memberships. |
| Operator migration | Direct URL for the schema-owning role on the same database and branch. Load the credential only in the operator’s secured session. |

Use TLS on both connections. Verify hostname and CA validation with `sslmode=verify-full` where supported, and confirm the appropriate libpq CA configuration. The pooled connection has two TLS legs. The Phase 8 diagnostic verifies client-side TLS and accepts distinct runtime and migration usernames. The runtime uses SQLAlchemy pre-ping and a pool of three plus two overflow connections. Connection and checkout timeouts are four and ten seconds respectively. Runtime transactions have a ten-second statement limit and a three-second lock limit. Psycopg automatic prepared statements are disabled for the pooled connection.

On the approved database, have the owner review this example after the schema is in place. Set the runtime login’s password using psql’s masked password prompt or approved secret management. Grant no owner membership, role management, schema creation or write access to the Alembic table.

~~~sql
CREATE ROLE impacttrace_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
GRANT CONNECT ON DATABASE impacttrace TO impacttrace_runtime;
GRANT USAGE ON SCHEMA public TO impacttrace_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
  public.users, public.sessions, public.repositories, public.repository_snapshots,
  public.source_files, public.software_components, public.dependency_edges,
  public.commits, public.analysis_jobs, public.impact_analyses, public.log_metadata,
  public.incident_events, public.incidents, public.reports, public.audit_logs
  TO impacttrace_runtime;
GRANT SELECT ON TABLE public.alembic_version TO impacttrace_runtime;
~~~

Verify revision and effective privileges through the runtime login. Check CRUD on the listed tables, inability to create or own objects and that the runtime role is outside Neon’s elevated role. Verify representative application reads and writes with authorized synthetic data.

~~~sql
BEGIN READ ONLY;
SELECT version_num FROM public.alembic_version;
SELECT has_schema_privilege(current_user, 'public', 'USAGE') AS schema_usage,
       has_schema_privilege(current_user, 'public', 'CREATE') AS schema_create,
       has_table_privilege(current_user, 'public.alembic_version', 'UPDATE') AS migration_write;
SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid();
ROLLBACK;
~~~

[Neon roles](https://neon.com/docs/manage/roles) · [Connection pooling](https://neon.com/docs/connect/connection-pooling) · [Restore procedures](https://neon.com/docs/postgres/backup-restore/branch-restore)

### Operator migrations and rollback

1. Verify the exact target using the approved direct connection. Before modifying data, confirm restore coverage, take an encrypted logical backup with `pg_dump` via the direct connection and rehearse restoring into an isolated database. Keep the backup and credentials outside Git.
2. In a secured session from `backend`, use the verified runtime and load the direct PostgreSQL URL into `DIRECT_DATABASE_URL`. Set `APP_ENV=development` for the CLI and `DATABASE_URL=sqlite:///:memory:` to remove any other live target from that shell. Run `python -m alembic current` and `python -m alembic heads`. This candidate upgrades the snapshot workflow interpretation schema to `0005` and preserves existing account status.
3. For an approved empty database or reviewed upgrade, inspect offline SQL for the intended revision range, then apply `python -m alembic upgrade head` once. Run `python -m alembic current` and `python -m alembic check` and verify the three supporting indexes listed in the [Phase 8 verification](live-provider-verification.md#neon-postgresql).
4. During a release, close API ingress through a Pages deployment with the API binding disabled and allow in-flight jobs to drain. Roll back to an already verified pair of frontend and backend versions if both are compatible with the current database. Restore the database to an isolated branch first if schema or data recovery is needed. A production restore, overwrite or downgrade requires separate approval.

### Registration email

Keep `REGISTRATION_MODE=disabled` on Render and `VITE_REGISTRATION_MODE=disabled` in Pages for the first hosted release. Leave Brevo settings and `OTP_DIGEST_SECRET` unset while registration is closed. Hosting with signup open requires separate approval, a verified Brevo sender, transactional credits, a server-only API key and a distinct OTP digest secret. Use HTTPS rather than SMTP. Retest real inbox receipt, resend, activation and login through the trusted Pages proxy before opening signup. See the [email verification runbook](authentication.md).

## Render

The current candidate requires Node on PATH during build **and** runtime for the script-language worker. Keep the backend npm lock next to the Python lock. The Blueprint sets NODE_VERSION and checks TypeScript loading during build. Verify runtime access by importing a synthetic mixed-language ZIP in an isolated preview before allowing public use. Stop on missing binaries or parser timeouts. Measure V8 and FastAPI memory together on the target. The hashed Python lock includes the native grammar wheels. No additional database migration is required.

| Setting | Candidate |
| --- | --- |
| Plan, region, root and Python | Free, Singapore, `backend`, Python 3.13.18, Node 22.24.0 for the parser |
| Build | `npm ci --ignore-scripts --no-audit && node -e "require('typescript')" && python -m pip install --require-hashes --only-binary=:all: -r requirements-linux.lock && python -m pip check && python -m scripts.check_native_runtime` |
| Start | The [Blueprint](../render.yaml) binds one Uvicorn worker to `0.0.0.0` and `PORT`. It disables proxy header interpretation and access logs, caps concurrency at 32, and allows up to 20 seconds for graceful request shutdown. |
| Health | `/health` reports liveness. `/ready` requires the service to read precisely one Alembic revision at `0005`. Production reuses each result for five seconds and allows one database probe at a time. Startup checks the schema revision before recovering queued work. |
| Settings | `APP_ENV=production`, pooled `DATABASE_URL`, generated `JWT_SECRET_KEY`, `PAGES_PROXY_SECRET`, exact Pages `ALLOWED_ORIGINS`, `REGISTRATION_MODE=disabled`, `ENABLE_DEMO_MODE=true`, `MAX_DEMO_ACCOUNTS=24`, `ENABLE_AI=false` |
| Deploy | Auto-deploy off. Use the separate migration procedure. Free Render has no dedicated pre-deploy command. |

Keep the direct database URL and operator GitHub token outside the web service. Leave Gemini credentials unset unless the connected verification succeeds and the feature is enabled. Use an independent Pages proxy secret generated from 32 random bytes encoded as URL-safe base64 without padding. Save it in protected settings at both hosts. Render rejects direct API traffic that lacks authenticated proxy attribution. Liveness and readiness remain available separately.

Free Render can suspend or restart the worker. PostgreSQL stores source, immutable snapshots, job payloads, incidents, sessions and report metadata. Multipart storage is request-scoped, and ZIP processing uses bounded memory. Startup resumes queued jobs and marks interrupted jobs for authorized retry. Avoid overlapping application starts against the same database and leave provider sleep behavior in place.

[Render Blueprint and pre-deploy availability](https://render.com/docs/blueprint-spec) · [Render Python version](https://render.com/docs/python-version) · [Health probes](https://render.com/docs/health-checks)

## Cloudflare Pages

| Setting | Candidate |
| --- | --- |
| Repository | Existing private repository, same CI-approved commit as the backend. Disable automatic production deployments. |
| Build | Root `frontend`, Node 22.24.0, `npm ci && npm run build`, output `dist`. Use `frontend/.node-version` or set `NODE_VERSION`. |
| Public build settings | `VITE_REGISTRATION_MODE=disabled`. Leave `VITE_API_BASE_URL` unset for same-origin API calls. |
| Functions production bindings | `API_UPSTREAM` is the exact HTTPS `onrender.com` origin. `API_PUBLIC_ORIGIN` is the exact HTTPS `pages.dev` production origin. |
| Functions production secret | `PAGES_PROXY_SECRET` is the encrypted binding matching Render. Use a compatibility date of 2026-11-17 or later for incoming request cancellation. |
| Preview | Keep the static bundle and the restricted signup UI. Leave production bindings unset. The API returns 503 on preview; use a local preview for full integration testing. |
| Routing and quotas | Route only `/api` and `/api/*` to Functions and select **Fail closed**. Preserve the SPA fallback, `_headers`, `_routes.json`, Monaco worker assets and deferred chunks. |

The Function uses the configured destination, refuses redirects, preserves API status and retry headers, and relays the scoped host-only refresh cookie. It replaces incoming proxy headers with its own authenticated values and the platform’s client IP. API responses use `Cache-Control: no-store`. Verify hosted IP attribution, spoof rejection, CSP, cookies, HSTS and cache behavior. Simulate a non-JSON quota response locally or with controlled browser interception and check the hosted Fail closed setting without exhausting the account quota.

[SPA routing](https://developers.cloudflare.com/pages/configuration/serving-pages/) · [Functions routing and Fail closed](https://developers.cloudflare.com/pages/functions/routing/) · [Encrypted bindings](https://developers.cloudflare.com/pages/functions/bindings/) · [Request cancellation](https://developers.cloudflare.com/changelog/post/2026-11-02-request-signal-default/)

## Signup and capacity

Approve closed public signup, existing authorized logins and the limited public demo before deployment. With signup closed, the API returns the same HTTP 403 before reading JSON or looking up an address. The legacy open mode still exposes the Phase 9 Medium finding. The public demo works independently.

On an approved empty target, an operator can add a developer through `python -m scripts.provision_developer` from `backend`. In an interactive terminal, set `APP_ENV=development`, use a disposable value for `DATABASE_URL`, and load the separately verified pooled runtime URL into `IMPACTTRACE_BOOTSTRAP_DATABASE_URL` from the secret store. The CLI checks TLS configuration and revision `0005`, prompts for a password without echo, and creates one developer with an audit entry. It leaves existing accounts and hosted signup policy intact. Close the terminal session after provisioning.

- Production allows 24 live demo accounts with eight-hour expiry, ten authentication operations per client address per minute, one demo creation at a time, and two simultaneous heavy analysis/export operations. The demo uses the checked-in fixture and makes no GitHub calls.
- Limits include 25 MiB compressed ZIP uploads, a 100 MiB expanded cap, 300 supported source files, 5 MiB selected source and 10 MiB log uploads. One job worker processes at most five pending jobs globally and two per user. Existing caps apply to repository and snapshot retention and retained analysis data.
- GitHub’s anonymous quota is shared by hosted egress. Authorized GitHub access can use a narrowly scoped request-specific token. Gemini remains disabled and the Engineering Assistant uses Local evidence.
- Rate and concurrency limits live in one process and reset on restart. Aggregate storage and audit growth, real cold-start recovery and hosted quota behavior require measurement. Use the hosted checklist before sharing the portfolio link.

[GitHub API rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)

## Repository intelligence activation

The current local schema head is `0005`. Manifest metadata uses existing JSON columns. GitHub, registry and OSV verification require outbound HTTPS and are bounded at the application. The backend needs both the locked Python runtime and the locked Node syntax worker. Leave `ENABLE_AI=false` until the connected provider check passes. Enabling semantic generation requires the server-side Gemini SDK, an approved free-quota model, `ENABLE_AI=true`, and `GEMINI_SEMANTIC_VERIFIED=true`. The default hashed runtime installation omits the optional SDK. Produce and verify a hashed Linux runtime for the SDK before activating it on Render. See [connected verification](intelligence-verification.md) and [native parser verification](native-runtime.md).

### Final candidate environment handoff

Windows live generation on 14 December 2026 used `gemini-3.1-flash-lite`. Follow the [disposable SQLite acceptance runbook](intelligence-verification.md#start-the-verified-configuration-locally) for enabled local use only. Production activation requires separate approval, credit and quota confirmation, a verified hashed Linux runtime including the SDK, and hosted privacy and failure tests.

| Location | Required release configuration |
| --- | --- |
| Neon | Approved Free project, branch and database. Save pooled TLS URL as `DATABASE_URL` for Render. Supply the direct TLS URL as `DIRECT_DATABASE_URL` only in the operator migration environment. Verify revision `0005` before enabling traffic. |
| Render | Use the verified candidate, backend root, exact Python and Node versions in the Blueprint, `APP_ENV=production`, `REGISTRATION_MODE=disabled`, `ENABLE_DEMO_MODE=true`, `MAX_DEMO_ACCOUNTS=24`, `ENABLE_AI=false`, `GEMINI_SEMANTIC_VERIFIED=false`, production `DATABASE_URL`, exact Pages URL in `ALLOWED_ORIGINS`, `JWT_SECRET_KEY` and a separate shared `PAGES_PROXY_SECRET`. Leave operator tokens and Gemini key unset. |
| Cloudflare Pages | Build from `frontend` with `npm ci && npm run build` and publish `dist`. Set `VITE_REGISTRATION_MODE=disabled` and leave `VITE_API_BASE_URL` unset for the same-origin proxy. Set `API_UPSTREAM` to the exact HTTPS Render origin, `API_PUBLIC_ORIGIN` to the exact HTTPS Pages origin, and the matching secret `PAGES_PROXY_SECRET` in production Functions only. Verify Fail closed and separate preview settings. |

Keep auto-deploy off. The publication and hosting steps require separately authorized execution after local acceptance.


## Recovery deployment

Configure Brevo HTTPS and the independent OTP digest secret on Render for authorized recovery while keeping both signup flags disabled. Review migration `0005` on an approved disposable PostgreSQL target before any production change. Render Free can remove local files on restart or sleep. Persistent production state belongs in PostgreSQL. Store the shared proxy secret as an encrypted Pages production binding and keep the production API upstream out of previews. [Render Free](https://render.com/docs/free) · [Pages bindings](https://developers.cloudflare.com/pages/functions/bindings/) · [Neon pooling](https://neon.com/docs/connect/connection-pooling)
