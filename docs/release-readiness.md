# ImpactTrace AI release readiness

## Verified public submission

The [public demo](https://impacttrace-ai.pages.dev/) works in Local Evidence Mode. The recorded production release is `35dc7623914785554e7ad95710da0f847a23865e` on `enhancement/intelligence-closure`. Its readiness code requires Alembic `0005`. The Cloudflare Pages and Render dashboards both show this exact production commit. Its GitHub push workflow succeeded. A read-only query on the Neon production database independently returned Alembic `0005`, and hosted readiness returned 200. Render and Neon show their Free plans. Direct production database role grants and point-in-time recovery remain separate release checks.

| Hosted check | Observed result |
| --- | --- |
| Homepage, login and registration routes | HTTP 200. Invalid registration input returned 422 and invalid credentials returned 401. |
| Render liveness and database readiness | HTTP 200. The initial batch took about 37 seconds, consistent with a cold start. Warm liveness and readiness took about 0.18 and 0.19 seconds. |
| Protected API routes | Production same-origin request returned 401. Direct Render request returned 403. Both staging preview checks returned 401. |
| Demo navigation | Browser opened Overview, Repository Health, Architecture Intelligence, Workflow Architect, Code Explorer, Impact Analysis, What-if Simulator, Pull Requests, Incidents, Log Explorer, AI Assistant, History, Reports and Settings. |
| Interactive demo | Synthetic data label, theme toggle, linked architecture evidence, what-if analysis, synthetic log upload, incident correlation and a downloaded PDF with a valid signature. |
| Session and ownership | Secure HttpOnly SameSite=Lax refresh cookie, cross-tab refresh, logout revocation and a 404 when a second demo session requested the first session's repository branches. |
| Browser and HTTPS | TLS endpoints served the expected CSP, HSTS, content-type and referrer headers. The tested demo flow emitted zero browser page exceptions. The landing page fit a 390 px Chromium viewport. |

An earlier operator check verified hosted Brevo OTP signup, recovery, and Python and Java ZIP imports. This pass used demo data and did not send email or repeat authenticated developer imports or a live PR analysis. Anonymous GitHub import can hit the hosted egress rate limit. TaskFlow and Gemini 3.1 Flash-Lite were verified against the local application API.

Separate local development checks passed 170 backend tests, 17 frontend unit tests, ESLint, TypeScript and the production build. Both release npm lockfile audits reported zero known vulnerabilities. The local recording workspace and its data are excluded from this documentation branch. The hosted demo requires neither the recording workspace nor a provider key.

The `0006` production migration remains pending separate approval and a verified recovery point. The public demo uses the existing release, and the production Gemini flags remain disabled. No new hosting services or billing changes were made during this verification.

## Workflow Architect refinement

The refined presentation is limited to the Workflow Architect surface and its semantic overlay. Repository visibility, consent and quota controls remain in effect. The strengthened evidence contract rejects cross-workflow and fabricated step references. The schema remains at `0005`. Windows passed the updated 218 automated checks, five public repository imports and a live synthetic Gemini acceptance. **Not ready for hosted release.** Native Linux CI and hosted acceptance remain open. [Workflow Architect verification and limits](workflow-architect.md)

## Intelligent Workflow Architect checkpoint

The workflow feature adds a new schema and application surface. **Not ready for hosted release.** Local testing passed the disposable SQLite and PostgreSQL migrations, protected snapshot access and mocked Gemini with automatic consent, quota fallback and cache verification. The operator confirmed current Free eligibility and a live synthetic workflow interpretation succeeded with a single generation request. Native Linux CI and hosted acceptance remain open. See the [workflow capability matrix and acceptance guide](workflow-architect.md) for the latest local evidence and [architecture](architecture.md) for analysis boundaries.

**Not ready for hosted release.** The local Windows checkpoint verifies recovery and the critical workspace journeys on disposable databases. Exact-commit native Linux CI, hosted proxy and cold-start acceptance, and a hosted Gemini rollout decision remain release gates. The supplied final brief, recovered handoff and repository documentation formed the requirements baseline. An independently versioned original master specification was unavailable.

## Requirement and evidence matrix

| Requirement | Status | Implementation and verification |
| --- | --- | --- |
| Restricted enrollment, persistent accounts, login, refresh and logout | Implemented and verified locally | `api/accounts.py`, `api/registration.py`, `security/auth.py`. API authorization and session tests, mocked registration OTP, browser handoff and restricted smoke. The user previously confirmed a genuine registration email. |
| Password recovery and session revocation | Implemented and verified locally and with live Brevo | `api/recovery.py`, `RecoverPassword.tsx`, recovery API and Chromium tests. Live Brevo accepted the new recovery message. The code from the inbox completed reset, and the tester confirmed the separate change notice. The API rejected the prior access and refresh credentials and old password, and accepted the new password for the original account ID. The test used disposable SQLite. |
| Immutable repository snapshots, ZIP and GitHub import, ownership | Implemented and verified with local fixtures | `api/repositories.py`, `security/inputs.py`, API ownership tests and mixed ZIP browser tests. A missing pinned revision now blocks scoped views. The connected Spring sample was imported at its retrieved revision and the local snapshot remained unchanged after freshness verification. |
| Architecture and source evidence | Implemented and verified locally | `repomind.py`, `polyglot.py`, `native_ast.py`, `Architecture.tsx` and `Files.tsx`. Python, JavaScript, TypeScript, JSX, TSX, Java, C and C++ fixtures passed. Windows parser ABI, graph, source and Monaco navigation ran locally. Compiler and runtime semantics remain outside the parser scope. |
| Impact, What-if and pull request comparison | Implemented and verified with local fixtures | `impacttrace.py` and `api/analysis.py`. Exact edit mapping, traversal, cycle and structural change tests. Chromium checks simulation and propagation navigation. A connected replay of the public Java PR #190 reported six changed files and zero affected components. The local GitHub journey used disposable SQLite. |
| Incident investigation, redacted logs, reports, history, settings, help and administration | Implemented and verified locally within test coverage | `incidentbrain.py`, `api/analysis.py`, `api/intelligence.py`, workspace routes and account controls. Local log and error fixtures, reports and PDF download, settings refresh, help, and server-enforced administrator access. Incident hypotheses require independent causal verification. |
| Registry and advisory evidence | Implemented and verified with both local fixtures and live public lookups | `api/health.py`, `registries.py`, `freshness.py`. The connected smoke retrieved PyPI, npm and Maven Central metadata and queried OSV using exact fixture versions. An unpinned package remained unresolved. GitHub commits, PRs, releases, tags, CI and check runs returned verified results for the sampled public repository. Local native manifest inventories do not resolve installed transitive versions. |
| Gemini semantic and source review | Implemented, verified with mocked provider on this checkpoint | `semantic.py`, `gemini.py`, `api/health.py`, `api/code_review.py`. Structured citation checks, owner/snapshot reuse and typed data egress are tested. Earlier connected architecture, dependency update, impact and source review checks used `gemini-3.1-flash-lite`. No live Gemini request ran during this audit. Project Free quota and regional eligibility require confirmation before activation. |
| SQLite and native PostgreSQL migration and reset concurrency | Verified locally | Fresh SQLite, SQLite `0003` upgrade, PostgreSQL 17.12 over local TLS for fresh and `0003` upgrade, no Alembic drift, preserved legacy account state. One winner across concurrent resets and rejection of old access and refresh credentials passed on both database engines. Final Alembic head is `0004`. |
| Themes, optics and responsive interaction | Implemented and verified on sampled Chromium routes | Same Neon Obsidian, Platinum Mocha and Liquid Optics. Both themes reviewed across 390, 768, 1024, 1440 and 1920 px in the workspace. Recovery also checked at 360 px. Fixture coverage includes keyboard, focus, contrast, reduced motion and mobile navigation. Physical devices, cross-browser and assistive-technology reviews remain pending. |
| Free deployment and security | Partially verified | Readiness and proxy rules, no-store responses, session and account ownership, parser boundaries and archive restrictions were reviewed locally. Native Linux, exact-commit CI, hosted ingress and cold-start behavior remain open. Production signup and Gemini flags remain disabled. |
| Dependency advisories | Verified for declared app pins and npm locks. Failed for the existing Windows installer environment | Backend npm, full frontend npm and production-only frontend npm audited successfully. The 35 locked Linux Python package versions returned no known advisory. The shared Windows environment includes `pip 24.3.1`, which returned 12 advisory records for one package, with duplicate notices across feeds. This checkout does not own that runtime. The Windows tooling environment and the Linux install gate remain separate. |

## Confirmed findings

| Finding | Severity and impact | Correction and evidence |
| --- | --- | --- |
| AUTH-01 Password recovery was incomplete | High, verified users could not recover access | Added first-party recovery, atomic reset and revocation, and verified expiry, attempt controls, purpose separation, one-winner concurrency and live email. |
| AUTH-02 SQLite login could attest against a previously read password | Medium, reset and session creation needed a shared serialization point | Login now rechecks the verified hash under the SQLite writer lock before inserting a session. Recovery API regression verifies old credential rejection and retained ownership. |
| UX-01 Stale snapshot links substituted the default revision outside Architecture | Medium, a report or analysis could open the wrong revision | All scoped views render unavailable and leave revision selection empty. Browser regression checks overview, code, impact, health, reports and assistant and explicitly selects a usable revision. |
| ANALYSIS-01 Diff context and header-like hunk contents became change evidence | Medium, inaccurate roots and blast-radius results | Read edited blocks within bounded hunks and map to the relevant graph side. Two deterministic fixtures verify changed lines and header-like payload handling. |
| AI-01 Generic quota message and incomplete evidence cache identity | Low, hard to time retries and cached citations could outlast changed provenance | Return an approximate wait for the applicable budget window and key semantic cache on complete evidence. Tests cover retry reasons, cache reuse and evidence identity. |
| UI-01 Recovery success title lost heading semantics | Low, navigation by headings missed confirmation | Preserved the heading and announced completion through a separate status element. Chromium exercises both the confirmation display and sign-in return. |
| DOC-01 Help omitted the native parser languages | Low, the in-product capability description was incomplete | Updated the Help answer to list all eight tested inputs and retain the static-analysis explanation. |
| TOOL-01 Shared Windows virtual environment has outdated pip | Medium for package installation and audit workflows | Advisory scan flagged the existing installer only. Production package pins have an independent clean advisory result. Updating that separate environment was outside the candidate edit scope. |

## Verification and handoff

The full Windows run recorded 135 backend tests, 13 frontend unit tests, 56 Chromium scenarios and one restricted-signup smoke. Ruff, TypeScript, ESLint, both production builds, the native parser probe and pip check passed. The publication scan found zero matches in 228 tracked entries and 57 build files. The exact-commit transcripts are in `backups/release-local-verification.log`, `backups/release-browser-verification.log` and `backups/release-postgresql-verification.log`. The read-only public provider and GitHub workflow transcript is `backups/release-public-provider-verification.log`. Each transcript begins with the tested revision. Screenshots are in the ignored `frontend/test-results` directory. Current local screenshots show the sign-in baseline and candidate, light and dark recovery, the invalid and complete states, the graph and evidence panel, and workspace views in both themes. [Visual review](theme-review.md) · [Performance](performance.md)

The first full browser attempt after the edits surfaced the missing completion heading role. A later run exposed a simulator test that started its graph assertion before the analysis response finished. The test now requires a successful simulation API response before applying the same graph assertions. These failures are part of the audit history. Use the final full run for the release decision.

No provider or cloud resources were created. The PostgreSQL cluster used loopback and TLS with test-only credentials. The live Brevo harness and test data are disposable. Native Linux execution, a complete per-control accessibility assessment, actual hosted behavior and the authorized publication run remain pending. Resume with those checks and the flagged installer issue. [Deployment](deployment.md) · [Release checklist](release-checklist.md)

From Windows PowerShell, start the local API on a new disposable database.

```powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\backend'
$impactPython = 'D:\ImpactTrace-AI\backend\.venv-clean\Scripts\python.exe'
$tempDatabase = (Join-Path ([IO.Path]::GetTempPath()) ('impacttrace-' + [guid]::NewGuid() + '.db')).Replace('\','/')
$env:APP_ENV = 'development'
$env:DATABASE_URL = 'sqlite:///' + $tempDatabase
$env:DIRECT_DATABASE_URL = ''
$env:REGISTRATION_MODE = 'disabled'
$env:ENABLE_AI = 'false'
& $impactPython -m alembic upgrade head
& $impactPython -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal, start the frontend.

```powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\frontend'
$env:VITE_REGISTRATION_MODE = 'disabled'
npm.cmd run dev
```

See the exact [live recovery command](authentication.md#live-recovery-acceptance) and [Gemini-enabled verification commands](intelligence-verification.md#connected-verification-from-powershell). Publication remains an operator action after authorization.

```powershell
git push --set-upstream origin HEAD:refs/heads/enhancement/intelligence-closure
```
