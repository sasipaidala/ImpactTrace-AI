# ImpactTrace AI release checklist

Review the [release verification report](release-verification.md) before advancing. Use authorized repositories and synthetic data for release tests.

## 10A · Local release preparation

- [x] Verify the private source rollback backup and preserve workstation data and virtual environments.
- [x] Verify the existing private GitHub destination and its empty branch state.
- [x] Prepare publication exclusions, a redacted Git index scan, a production asset scan and a reviewed screenshot set.
- [x] Implement disabled signup, isolated demo access, exact proxy boundaries and release readiness checks.
- [x] Lock the Linux runtime with hashes and prepare separate lint, test and optional AI requirements.
- [x] Add GitHub Actions checks for Linux install, audits, lint, the full regression suite and publication safety.
- [ ] Initialize or adopt the approved Git checkout as the canonical source workspace.
- [x] Reproduce the Windows frontend install from the lockfile in an isolated directory.
- [ ] Complete native Linux installation and the exact Linux Python advisory scan. Connected Windows Ruff and advisory checks passed.

## 10B · Private GitHub publication

- [ ] Receive approval to publish the reviewed files to `sasipaidala/ImpactTrace-AI` while it remains private.
- [ ] Verify the staged file list, exact staged blobs, initial commit and destination. Rerun the redacted scan if any content changes.
- [ ] Confirm GitHub Actions can use included Free runner minutes without paid overage. Push the approved source and verify the private repository contents and commit history.
- [ ] Verify the exact commit passed both Actions jobs, including Linux dependency installation, advisories, Ruff, all Chromium cases and the production build scan. Resolve red checks before approving any production promotion.

## 10C · Cloud deployment

- [ ] Receive approval for closed public signup with public demo, free Render and Cloudflare resources, and the named database or isolated branch. Confirm signed-in account capacity and geography.
- [ ] Verify Neon role separation, TLS, pool configuration, permissions, restore coverage and migration state against the approved target. For an empty target, complete the one-time migration and provision authorized test accounts through a restricted operator procedure. Retain Phase 8 records.
- [ ] Configure Render and Pages for the reviewed commit and leave auto-deploys disabled. Configure protected shared proxy credentials and exact origins. Confirm previews exclude production API bindings.
- [ ] Record the actual HTTPS Pages and Render URLs, release commit, migration revision, and rollback target. Keep Gemini disabled.

## 10D · Hosted verification and portfolio launch

- [ ] Verify landing, HTTPS redirect and HSTS, `/health`, `/ready`, repeated deep-link reloads, hosted HTML CSP and local Monaco worker asset delivery. Check desktop and mobile viewport layouts.
- [ ] Verify demo creation and expiry behavior, disabled signup for both synthetic existing and unused addresses, approved login, refresh, cross-tab sign-out and cookie attributes. Verify ownership across two approved test accounts.
- [ ] Verify anonymous public GitHub ingestion and authorized private ingestion as applicable, architecture, dependency views and both minimaps, Monaco source navigation, impact analysis, what-if simulations, incidents, Local evidence assistant, report generation, PDF downloads and settings. Record PostgreSQL restart persistence. Hosted PR analysis needs a separate authorized check. Java PR #190 passed on connected Windows.
- [ ] Verify direct API denial on Render, proxy header stripping and attribution, a bounded hosted rate-limit case, CSRF/origin controls, private no-store responses and hosted security policy headers. Verify Pages Fail closed using settings and a controlled quota error simulation.
- [ ] Verify real Render cold-start recovery after idle time, interrupted-job recovery with synthetic data, temporary upload handling, safe quota behavior and aggregate storage. Record actual behavior.
- [ ] Review remaining limitations and approve the portfolio URL only when hosted evidence is sufficient.

## Final candidate gates

- [x] Record 14 December Windows Gemini synthetic generation, GitHub metadata, Java PR #190, C workspace, registry and OSV results.
- [x] Record the connected dependency audits and Ruff results, and rerun the corrected local Python suite and disposable Alembic checks.
- [x] Verify email registration with mocked delivery and SQLite migration `0003`, including the upgrade from `0002`.
- [x] Verify migration `0004`, concurrent recovery and session revocation on an approved disposable PostgreSQL target before hosting.
- [x] Record separate live inbox receipts for the Brevo recovery OTP and password-change notice. Keep Render and Pages signup disabled.
- [ ] Run Gemini-enabled interactive acceptance on disposable SQLite with approved source.
- [ ] After publication is authorized, push only the candidate branch with the command below and capture both job results on the exact final SHA.
- [ ] Review Linux ABI checks, pinned binary install, Ruff, backend and frontend suites, Chromium, restricted-registration smoke, production builds, npm and Python advisory audits, and credential scan.
- [ ] Verify the named Neon target, Render and Pages settings, proxy security, authenticated session behavior and hosted acceptance before promotion. Keep production Gemini disabled.

```powershell
git push --set-upstream origin HEAD:refs/heads/enhancement/intelligence-closure
```
