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
- [ ] Complete native Linux installation and the exact Python advisory scan. Obtain a successful Ruff run.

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
- [ ] Verify anonymous public GitHub ingestion and authorized private ingestion as applicable, architecture, dependency views and both minimaps, Monaco source navigation, impact analysis, what-if simulations, incidents, Local evidence assistant, report generation, PDF downloads and settings. Record PostgreSQL restart persistence. Live PR analysis needs a separate authorized PR.
- [ ] Verify direct API denial on Render, proxy header stripping and attribution, a bounded hosted rate-limit case, CSRF/origin controls, private no-store responses and hosted security policy headers. Verify Pages Fail closed using settings and a controlled quota error simulation.
- [ ] Verify real Render cold-start recovery after idle time, interrupted-job recovery with synthetic data, temporary upload handling, safe quota behavior and aggregate storage. Record actual behavior.
- [ ] Review remaining limitations and approve the portfolio URL only when hosted evidence is sufficient.
