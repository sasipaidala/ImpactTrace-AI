# Live provider verification

## Final candidate connected checks

The user completed connected Windows verification on 14 December 2026. GitHub revision, commits, PRs, releases, tags, CI and check runs were verified. Java workspace verification and PR #190 passed. C workspace verification passed with no PR supplied. PyPI, npm, Maven Central and OSV requests succeeded. Gemini 3.1 Flash-Lite served all four synthetic application-level scenarios through SDK 1.75.0 on Python 3.13.2. See [connected evidence and local acceptance](intelligence-verification.md). Current production activation and hosted verification remain pending. No live Neon operation was performed during final preparation.

## Historical Phase 8

Updated 11 December 2026. Provider access from normal Windows PowerShell and the restricted workspace was checked separately. The original `.env`, provider credentials and `ENABLE_AI=false` were preserved.

| Check | User-run Windows PowerShell | Codex verification |
| --- | --- | --- |
| GitHub | Authenticated reads and application import passed. The pinned snapshot contained 466 components and 249 dependency relationships. Live PR analysis was skipped because no authorized PR was supplied. | Local API and browser regression tests passed against fixtures. Earlier sandbox DNS failures blocked GitHub and archive requests. |
| Neon connectivity and schema | Pooled and direct `SELECT 1` and TLS negotiation passed. All 15 application tables were present and the ORM schema was compatible. | Local SQLite persistence and the earlier disposable SQLite migration round trip passed. Earlier sandbox DNS failures blocked a direct Neon run. |
| Migration `0002` | Upgraded live Neon from `0001` to `0002`. The live revision and app head matched. All three supporting indexes were present and valid. | Offline PostgreSQL SQL generation passed earlier. |
| PostgreSQL application persistence | The live workspace test passed with two isolated synthetic accounts. Logs and incident state survived an API process restart. The synthetic records were retained. | The equivalent workspace smoke ran on disposable SQLite. |
| Gemini direct generation | SDK initialization and discovery of 70 models passed. The configured route and expected serving route were `gemini-3.7-flash` and `gemini-3.8-flash` respectively. Direct generation returned the expected reply and reported `gemini-3.8-flash`. | The installed SDK was tested with a simulated HTTP transport. Earlier sandbox DNS blocked provider requests. |
| Engineering Assistant | Earlier adapter attempt returned HTTP 503. The latest returned HTTP 504. The full `scripts.verify_workspace --gemini` check has yet to run live. | Controlled SDK, API and browser tests cover evidence selection, opt-in, deterministic analysis and fallback. `ENABLE_AI=false` remains configured. |
| Dependency checks | `pip check` passed. Both npm audits returned zero vulnerabilities. The later exact clean Windows Python advisory scan found no known vulnerabilities. | Independent `pip check` passed. Native Linux installation and advisory checks remain pending in Phase 10. |

## Local verification

- The closure run passed 94 automated tests. All 93 existing cases passed, along with one new controlled SDK case for upstream HTTP 504. The totals were 57 backend, 9 frontend unit and 28 Chromium tests. TypeScript, ESLint and the production build passed. Existing toolchain warnings remain.
- Chromium used the bundled frontend, real FastAPI routes and fresh SQLite previews per spec file. The suite exercised both minimaps, Monaco and its diff editor, Recharts, Motion and reduced motion, responsive routes, session recovery and the Local evidence UI. A simulated Gemini-ranked response verified the UI label, serving model and fresh opt-in on the next request.
- The installed Google SDK sent the expected structured request to a simulated HTTP transport. Controlled tests verified HTTP 429, 503 and 504 handling without retries, timeout fallback, malformed and unknown reference rejection, request and response sanitization, private repository isolation and unchanged local graph and impact history. Links are rendered only for files present in the selected snapshot. The synthetic assistant verification command was also exercised against the actual application route with a stubbed provider.
- The closure run repeated the local HTTP smoke with two isolated developer accounts, a synthetic ZIP and sample logs. The AST graph contained 20 components and 20 edges. It verified pinned source reads, impact, simulation, PDF generation, ownership isolation, settings, and persistence of the repository, snapshot, graph, analysis history, logs, incident status and report metadata after a new API process started. Session refresh and logout passed. The database was disposable SQLite.
- The initial JavaScript entry and preloaded runtime total 249,791 bytes. Six Chromium pairs gave a 586 ms median cold landing and 414 ms median same-page reload. The landing route and React Flow chunks loaded concurrently after the entry. [Performance measurements](performance.md#phase-8-landing-follow-up).

## Verified live GitHub and Neon workflows

### GitHub repository

The Windows PowerShell application smoke imported the authorized public repository into disposable SQLite and analyzed the pinned commit statically. It verified 466 components, 249 dependency relationships, AST architecture, dependency analysis, source navigation, change impact, what-if simulation and the Local evidence assistant. Registration, login, ownership isolation, PDF generation, persisted history, settings, session refresh and logout also passed. The live PR workflow remains unverified because no authorized PR was supplied. [Verified repository](https://github.com/Srihari20014/QR-Code-and-Digital-Business-Card-Generator).

### Neon PostgreSQL

The read-only diagnostic verified TLS on both PostgreSQL endpoints, all 15 application tables, ORM compatibility and the three valid indexes below. PostgreSQL chose sequential scans in the tested environment. Those plans establish no measured improvement in live query performance.

| Migration `0002` index | Table | Columns in order |
| --- | --- | --- |
| `ix_snapshots_repo_created` | `repository_snapshots` | `repo_id`, `created`, `id` |
| `ix_jobs_repo_created` | `analysis_jobs` | `repo_id`, `created`, `id` |
| `ix_events_snapshot_fingerprint_time` | `incident_events` | `snapshot_id`, `fingerprint`, `timestamp`, `id` |

The separate live write test verified registration and authentication, ownership isolation, repository analysis and history, PDF generation, settings, session refresh and logout. Synthetic logs and incident status persisted across an API process restart. The two synthetic accounts and their records remain in Neon.

## Gemini adapter review

| Behavior | Direct smoke request | Application adapter |
| --- | --- | --- |
| Route selection | Selects a configured allowlisted route using live model discovery. Google reported serving `gemini-3.8-flash`. | Uses the configured primary route and may try the configured fallback once after an upstream 404. The isolated workspace probe disables the model fallback for its one request. |
| Prompt and output | Asks for a short `OK` reply as plain text with a 120-token output cap. | Sends a fixed topic, temporary evidence labels and allowlisted numeric, Boolean and type facts. Uses a system instruction, JSON schema and a 500-token output cap. The schema limits results to four labels from the request. |
| Client lifecycle | Reuses the SDK client for model discovery and direct generation. | Opens an SDK client for the evidence request and closes it afterward. Both SDK paths set a 12-second HTTP timeout and one SDK attempt per model. |
| Failures and validation | Reports provider status and the model returned on success. | HTTP 429, 503 and 504, DNS and other transport errors fall back to Local evidence without retrying the failed generation. They trigger a 60-second provider cooldown. Malformed output, duplicate labels and labels absent from the request are rejected. |

The successful direct reply and HTTP 503 and 504 from the adapter do not establish which factor caused the failures. Runtime model selection, timeout, generation settings and evidence validation were preserved. A controlled SDK regression covers upstream HTTP 504, sanitized client messages, one attempt and cooldown.

The assistant produces source links and explanations from the selected snapshot and recorded analysis. The question, repository identifiers, paths, credentials, raw source and logs stay out of the provider prompt. Private repositories and ZIP uploads use Local evidence. Keep `ENABLE_AI=false` until the full `scripts.verify_workspace --gemini` workflow returns validated evidence, the project has confirmed Free Tier quota, and the user explicitly approves activation. [Gemini API terms](https://ai.google.dev/gemini-api/terms).

## Follow-up verification

Live PR analysis and live Gemini application generation remain unverified. Keep Gemini disabled. The user later completed the clean Windows runtime advisory scan with zero findings. See the [release verification report](release-verification.md) for the exact Linux production lock and pending CI checks.

### Optional SDK audit

Run from `backend` in Windows PowerShell if separately evaluating the optional SDK. This needs access to PyPI and the advisory service.

```powershell
$phase9AuditVenv = Join-Path $env:TEMP ('impacttrace-audit-' + [guid]::NewGuid().ToString('N'))
.\.venv\Scripts\python.exe -m venv $phase9AuditVenv
$phase9AuditPython = Join-Path $phase9AuditVenv 'Scripts\python.exe'
& $phase9AuditPython -m pip install pip-audit
& $phase9AuditPython -m pip_audit -r requirements-ai.txt
```

This audits runtime and optional AI requirements from a separate environment. `pip check` checks installed dependency consistency. It supplies no advisory results.
