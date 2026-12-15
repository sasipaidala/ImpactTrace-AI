# ImpactTrace AI application security audit

## Final release dependency and regression evidence

On 14 December 2026 the operator reported zero vulnerabilities in the full and production-only frontend npm audits and the backend npm audit, no known vulnerabilities in the strict Python requirements audit, and a clean Ruff run. The Python suite passed 115 tests in the operator run and in the local release rerun. Both reported the non-fatal Starlette TestClient/HTTPX compatibility deprecation. No dependency upgrade was required for this release. The connected package queries concern specific fixtures. Native Linux runtime advisory verification and hosted security verification remain pending.

## Historical Phase 9 assessment

Reviewed 11 December 2026. Phase 9 exercised the application on loopback using disposable SQLite databases and synthetic provider responses. The user also ran a live anonymous GitHub import into disposable SQLite. Scope included the React client, FastAPI routes, session lifecycle, SQLAlchemy ownership and storage, Alembic schema, imports, logs, reports, provider adapters, deployment configuration and publication exclusions. Phase 8 remains the record of live Neon validation.

The assessment used OWASP Top 10 2025, OWASP API Security Top 10 2023, ASVS 5.0.0 (stable), and OWASP GenAI LLM Top 10 2026. Relevant ASVS areas included validation, frontend, API, file handling, authentication, sessions, authorization, communications, configuration, data protection and security logging. Severity reflects reachable behavior, prerequisites and impact. [OWASP Top 10](https://owasp.org/projects/top-ten/) · [API Security Top 10](https://api-security.owasp.org/editions/2023/en/0x00-header/) · [ASVS](https://asvs.owasp.org/downloads/) · [GenAI LLM Top 10](https://genai.owasp.org/resource/owasp-genai-llm-top-10-2026/).

## Executive assessment

| Classification | Critical | High | Medium | Low |
| --- | ---: | ---: | ---: | ---: |
| Confirmed | 0 | 0 | 6 | 1 |
| Confirmed and remediated | 0 | 0 | 5 | 1 |
| Confirmed and open | 0 | 0 | 1 | 0 |
| Conditional risk, hardened | 0 | 1 | 0 | 1 |

The local ownership matrix denied cross-account source, results, logs, reports, writes and exports. An administrator could read audit metadata and was still subject to workspace ownership. The user verified the hardened anonymous GitHub import. Signup still reveals duplicate email addresses by outcome. The clean Python advisory run and hosted controls remain deployment gates. See the [threat model and authorization matrix](threat-model.md).

## Findings and treatment

### ITA-09-01 · Medium · Session revocation during refresh

- **Affected and root cause** — Sign-out depended on the refresh hash sent by the browser. A browser holding a previous cookie after rotation could miss the active session row, leaving a valid access session alive.
- **Evidence and remediation** — The controlled lifecycle tests verified revocation by current cookie and verified bearer session ID, and password change invalidated all earlier sessions. Refresh rotation preserves absolute expiry. Tests passed in test_rotation_logout_revokes_session_with_previous_cookie and test_session_validation_and_password_revokes_other_browser.
- **Residual** — Independent sessions remain active until their own sign-out, expiry or password change. A session-management screen is pending.

### ITA-09-02 · Medium · Private state survived sign-out in another tab

- **Affected and root cause** — A mounted workspace had no notification when another same-origin tab replaced or signed out of the shared browser session. Its private views could remain visible until another API operation detected expiry.
- **Evidence and remediation** — The bundled Chromium scenario verified that sign-out cleared the original tab's workspace and refresh cookie, and that browser storage held only the theme. BroadcastChannel propagates session changes and repository deletion. Web Locks coordinate cookie mutations where supported. API responses and exports check the original session generation. The Chromium security scenario and API cache tests passed.
- **Residual** — Other device sessions are independent. Cross-tab and back-forward behavior beyond Chromium remains unverified. Downloaded or copied content is under the device user's control.

### ITA-09-03 · Medium · Gaps in incident and export redaction

- **Affected and root cause** — Structured log fields and traceback contexts could preserve driver-qualified database URLs or refresh-token values. Some fields were truncated before matching, and the HTTP method field accepted arbitrary text.
- **Evidence and remediation** — A controlled log fixture verified synthetic connection and refresh credentials were absent from the retained record and CSV. Redaction precedes truncation for structured fields. HTTP methods use an allowlist and CSV neutralizes formula prefixes. The log redaction and CSV regression passed.
- **Residual** — Prior records and custom secret formats may retain sensitive values. Phase 8 records remain intact. Review logs and exported evidence before sharing.

### ITA-09-04 · Medium · Work performed before authorization and archive bounds

- **Affected and root cause** — Protected uploads parsed multipart bodies before authentication. ZIP central-directory allocation preceded the entry limit. Deep paths and binary Python inputs could enter processing.
- **Evidence and remediation** — Uploads now check the session and applicable ownership or account type before multipart parsing, and authorize again at write time. ZIPs are checked for directory size, depth, duplicate paths, types, encryption, expansion, compression and source limits. Controlled ZIP and role regressions passed.
- **Residual** — Accepted uploads consume bounded I/O and memory. Standard single-part, stored and deflated ZIP files are supported. Files are read in memory and are never extracted to the filesystem.

### ITA-09-05 · Medium · Stored data and job growth

- **Affected and root cause** — Repeated scan requests could create completed job rows and redundant work. New demo accounts, change results and reports lacked explicit storage ceilings.
- **Evidence and remediation** — Scan submission and retry share admission. A queue allows five active jobs and two per workspace. A repository can retain 32 job rows and reuses completed jobs for identical snapshots. The service allows 120 active demo accounts, 100 change analyses per snapshot and 60 reports per snapshot. Storage-limit and ZIP job reuse tests passed. Existing persisted records were preserved.
- **Residual** — Registered account count, audit growth and distributed traffic need monitoring and hosted safeguards. In-memory throttling protects one process. Shared resource exhaustion and legitimate bursts remain possible.

### ITA-09-06 · Low · Report child identifier existence oracle

- **Affected and root cause** — Report generation loaded an explicitly selected analysis or incident globally before checking the snapshot. Some modes returned different outcomes for foreign and nonexistent records.
- **Evidence and remediation** — Lookups bind the record ID to the authorized snapshot in the query. The authorization matrix verified identical HTTP 404 for foreign and nonexistent children. Private contents remained ownership-gated.
- **Residual** — Identifiers are treated as non-secret and authorization is evaluated per request.

### ITA-09-07 · Medium · Signup reveals duplicate email addresses

- **Affected and root cause** — Immediate signup issues a session for a valid unused email. A duplicate registration returns HTTP 409, which exposes account existence by outcome.
- **Evidence and treatment** — Duplicate signup uses generic text and performs comparable password work. Unknown emails and incorrect passwords return the same sign-in error. The source-based limiter returns HTTP 429 with a retry interval. The signup outcome difference remains.
- **Residual** — A general public launch needs a decision on verified enrollment with uniform responses. Password recovery, verified email ownership, breached-password screening and MFA are pending.

### ITA-09-08 · High potential · Shared GitHub credential authority

- **Affected and root cause** — The previous metadata guard rejected repositories reported as private, while later reads reused the operator token. This depended on consistency of GitHub visibility and related resources across requests. No unauthorized private-repository read was observed.
- **Evidence and remediation** — User-facing calls now use anonymous GitHub access or a token supplied for the current request. The controlled provider test verified that an operator credential was absent from an uncredentialed workspace request. Redirect verification bound the archive to its repository and commit, with no authorization header at codeload. The isolated private-token import and PR fixture also passed.
- **Live closure** - The user's Windows command supplied `--github-repo` without `--allow-private`. In `github_fixture`, this makes both metadata and revision lookup use `None` and sends no GitHub token to `POST /api/v1/repositories/github`. The endpoint resolves an empty request token to `None` and sends no GitHub authorization header for the archive or other provider reads. The disposable SQLite workspace produced a pinned graph with 466 components and 249 dependencies. Source, impact, simulation, Local evidence, registration, login, ownership, PDF, saved history, settings, refresh and logout passed.
- **Residual** - Anonymous GitHub calls use a lower shared quota. Live PR analysis was skipped. Explicitly authorized operator diagnostics can still use the separate token. Hosted egress and rate limits remain unverified.

### ITA-09-09 · Low potential · Deployment trust and response policy

- **Affected and root cause** — Production configuration accepted HTTP origins and PostgreSQL URLs without an explicit TLS requirement. The Pages proxy forwarded broad inbound headers, and some early errors lacked private response headers.
- **Evidence and remediation** — Production requires explicitly trusted HTTPS origins and PostgreSQL TLS. The proxy allowlists forwarded headers and forces no-store. API early rejection includes the boundary headers. Proxy, database configuration and Chromium CSP checks passed.
- **Residual** — Hosted HTTPS, cookies, proxy attribution, provider failure paths and database permissions need Phase 10 verification. Certificate and hostname verification depend on the configured PostgreSQL TLS mode.

## Control assessment

| Control | Local evidence and residual scope |
| --- | --- |
| Authentication | Argon2id uses 32 MiB, three iterations, two lanes, a 16-byte salt and a 32-byte hash. Signup and password change accept 12–128 characters. Access uses HS256 JWTs with fixed issuer and audience, typed claims and a ten-minute maximum. Authentication also requires an active database session. Developer sessions have seven-day absolute expiry. Demo sessions end eight hours after account creation. |
| Authorization | Tests covered foreign repositories, snapshots, job reads and retry, source, graphs, analyses, simulation, PR routes, incidents, report creation and deletion, CSV, JSON, PDF, and assistant. Cascading deletion removed dependent rows in SQLite. Admin role grants audit access and preserves owner checks for workspace resources. |
| Browser and CSRF | Session cookies are HttpOnly and SameSite=Lax, with Secure in production and a path limited to auth routes. Cookie mutations require an approved Origin. Workspace mutations require a bearer token. Only the theme persists in localStorage. The repository cache uses bounded in-memory state. TanStack Query and Zustand persistence APIs are unused. |
| SSRF and uploads | The repository URL parser accepts canonical HTTPS GitHub slugs. Outbound repository traffic uses two exact hostnames, one validated archive hop, size and time bounds and standard TLS. Synthetic destinations and redirects were exercised. DNS change and hosted network egress controls remain unverified. |
| Injection | SQLAlchemy uses bound parameters and escapes search wildcards. React and Monaco display text. Report strings are escaped for PDF, and CSV export neutralizes formula-leading cells. Source and proposed changes remain statically parsed. DOMPurify remains pinned to 3.5.0 through the frontend override. |
| Assistant | ENABLE_AI=false was verified in configuration. Mocked-provider coverage includes instruction-like source metadata, malformed output, fabricated IDs, timeout, fallback, private snapshot isolation and separate deterministic risk results. The adapter receives anonymous facts and a fixed topic when explicitly allowed. The model has no tools. |
| Errors and audit | Client 500s are generic. App logs record categories for failed authentication, denied authorization, rate limits, uploads and provider failures. Render disables the API access log. Admin audit uses a role-gated, bounded metadata query. |
| Database and privacy | Disposable migrations reached revision 0002 without pending schema changes. Scoped deletion and restart persistence passed locally. Hosted permissions, certificate verification, backup retention and account deletion policy are open. |

## Verification and dependencies

| Check | Phase 9 result |
| --- | --- |
| Backend pytest | 73 passed. Existing Starlette TestClient deprecation warning. |
| Frontend units | 10 passed. |
| Playwright Chromium | All 29 scenarios passed on the first attempt against the clean backend at final closure. The demo-onboarding timeout from the earlier Phase 9 run did not recur. |
| TypeScript, ESLint and Vite build | Passed again at final closure. Initial JS entry and preload total 250,813 bytes. Existing deferred Monaco size and dependency directive warnings remain. |
| Local workspace smoke | Disposable SQLite. Pinned 20-component, 20-edge graph. Source navigation, impact, simulation, Local evidence, incident persistence across restart, PDF, sessions and ownership passed. |
| npm audit and npm audit --omit=dev | The user's Windows PowerShell run completed both checks and found zero vulnerabilities in each. |
| Python pip check | Passed in the user's original environment and in `.venv-clean`, including after installing test and optional AI packages. |
| Python pip-audit | The original inherited environment contained the affected Soup Sieve package. The later user-run pip-audit 2.10.1 audit of the exact 33-package clean Windows runtime reported no known vulnerabilities. Native Linux advisories are pending. |
| Redacted secret scan | Scanned project files, generated assets and legacy archive members for configured credentials and common signatures. Four matches were synthetic database fixtures. No source maps or VITE environment keys were present. The scan did not cover image pixels or every secret format. |

### Python environment isolation

The completed user audit reported Soup Sieve 3.0.4 for CVE-2026-126190 / GHSA-mmhr-3c5m-f64f. The maintainer advisory concerns excessive CPU use when matching descendant CSS selectors against untrusted documents. Version 4.0.0 fixes the issue. [Official Soup Sieve advisory](https://github.com/facelessuser/soupsieve/security/advisories/GHSA-mmhr-3c5m-f64f).

The original Python 3.13.2 virtual environment had `include-system-site-packages = true`. Installed metadata showed a global dependency chain from Wikipedia 1.4.0 through Beautiful Soup 4.15.0 to Soup Sieve 3.0.4. The runtime, development and optional AI manifests omit all three packages. Application, test, diagnostics and migration source contain no imports or usage of them. The advisory applies to the inherited package. ImpactTrace's verified runtime does not load it or process untrusted HTML with Soup Sieve.

Created `.venv-clean` with `include-system-site-packages = false`. PyPI DNS blocked the initial install. The standard runtime subsequently installed from cached wheels and resolved 33 packages before adding test tools. Distribution and import checks confirmed that the three unrelated packages were absent. Startup and the workspace smoke passed on that runtime alone. Installed the declared pytest and optional Google SDK from cached wheels and reran the 73-test backend suite, including mocked SDK cases. The configured Ruff wheel was unavailable, so backend Ruff lint remains unverified for this closure. Existing package declarations, credentials, the original environment and live database records were preserved.

The user successfully audited `backend/.venv-clean/runtime-freeze.txt` in Windows PowerShell using pip-audit 2.10.1 from an isolated environment. The result was **No known vulnerabilities found**. Dependency hash warnings were recommendations. The runtime freeze was captured before installing test and optional AI dependencies.

Render is configured to install from the hashed Linux runtime lock using binary wheels only. The Windows and Linux inventories differ because `tzdata` is selected only on Windows. CI must verify the wheels and advisory status on Linux before deployment. See the [release report](release-verification.md).

## Modified files

| Area | Paths |
| --- | --- |
| Backend runtime | `backend/app/`: `config.py`, `database.py`, `main.py`, `preview.py`, `services.py`, `api/accounts.py`, `api/analysis.py`, `api/common.py`, `api/intelligence.py`, `api/repositories.py`, `engines/incidentbrain.py`, `integrations/github.py`, `security/auth.py`, `security/inputs.py` |
| Diagnostics and backend tests | `backend/check_integrations.py`, `backend/scripts/benchmark_performance.py`, `backend/scripts/verify_workspace.py`, `backend/tests/test_api.py`, `backend/tests/test_engines.py`, `backend/tests/test_provider_integrations.py` |
| Frontend and proxy | `frontend/src/api.ts`, `frontend/src/main.tsx`, `frontend/functions/api/[[path]].js`, `frontend/public/_headers`, `frontend/tests/api-cache.test.mjs`, `frontend/tests/pages-proxy.test.mjs`, `frontend/e2e/security.spec.mjs` |
| Configuration and records | `.env.example`, `.gitignore`, `render.yaml`, `README.md`, `IMPLEMENTATION_STATUS.md`, `docs/deployment.md`, `docs/limitations.md`, `docs/security.md`, `docs/security-audit.md`, `docs/threat-model.md` |

### Clean runtime advisory commands

From normal Windows PowerShell, audit the saved runtime-only freeze. This excludes pip, audit tools, pytest, optional AI packages and workstation globals.

~~~powershell
Set-Location 'D:\ImpactTrace-AI\backend'
.\.venv-clean\Scripts\python.exe -m pip check
$phase9RuntimeFreeze = (Resolve-Path '.venv-clean\runtime-freeze.txt').Path
$phase9AuditPython = Join-Path $env:TEMP 'ImpactTrace-Audit\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $phase9AuditPython)) {
    $phase9Audit = Join-Path $env:TEMP ('impacttrace-audit-' + [guid]::NewGuid().ToString('N'))
    py -3.13 -m venv $phase9Audit
    $phase9AuditPython = Join-Path $phase9Audit 'Scripts\python.exe'
    & $phase9AuditPython -m pip install 'pip-audit==2.10.1'
}
& $phase9AuditPython -m pip_audit --no-deps --disable-pip -r $phase9RuntimeFreeze
~~~

If the freeze needs regenerating, use a separate standard venv with only `requirements.txt` installed. Run `pip check` and capture `pip freeze` before installing pytest or the optional SDK. To finish the standalone lint check, install `ruff==0.15.12` in `.venv-clean` and run `python -m ruff check app tests` with that interpreter.

## Phase 10 gates

1. Complete native Linux installation and advisory auditing of the exact release lock. Resolve applicable findings.
2. Approve and activate backend-enforced closed signup with public demo. Closed mode mitigates the Medium enumeration finding by denying signup before inspecting requests or accounts. The finding remains applicable in open mode. Verify rejection, client attribution, quotas and cache behavior at both hosted boundaries. Introduce shared protection before adding workers or replicas.
3. Verify hosted TLS, HSTS, CSP, exact origins, secure cookies, Monaco, uploads, download isolation and sign-out.
4. Confirm least-privilege runtime database access, the separate direct migration connection, retention and backup policy.
5. Review staged names and file content before any approved publication. Keep the root environment, local databases, archive backups, diagnostic logs, private screenshots, HARs, test output and private keys outside the publication set.
6. Verify hosted GitHub egress and quotas and an authorized live PR when provider verification is in scope. Gemini activation remains separate.


## Recovery verification

Local regression coverage checks opaque challenges, uniform eligibility responses, prohibited account classes, origin enforcement, purpose separation, expiry, concurrent SQLite resets and old-session rejection. Native PostgreSQL concurrency and hosted timing distributions remain release gates. [Release-readiness report](release-readiness.md)
