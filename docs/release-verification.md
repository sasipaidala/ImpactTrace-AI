# Release verification

The final candidate includes the [14 December connected Windows results](intelligence-verification.md) and [local release checks](../IMPLEMENTATION_STATUS.md). Native Linux jobs, an enabled local acceptance pass, and hosted validation remain distinct gates. The current candidate has not been published.

## Historical Phase 10A

The figures below describe an earlier checkpoint. See the [implementation status](../IMPLEMENTATION_STATUS.md) for the current benchmark comparison, verification and connected checks still required.

Reviewed 11 December 2026. Local release preparation is ready for private publication review. Native Linux verification, GitHub Actions and hosted verification remain gates.

| Area | Evidence and status |
| --- | --- |
| Workspace and rollback | The original project lacked Git metadata. All 182 source and configuration files in the pre-change archive matched after decrypting under the same Windows account. The archive is outside the publication directory and uses Windows DPAPI. It is a workstation rollback copy. It excludes generated dependency trees and local databases. Preserve the Windows profile needed to decrypt it. |
| GitHub | Connected GitHub verified that `sasipaidala/ImpactTrace-AI` is private, has no branches, names `main` as default, and grants push and administrator access. The original workspace denied writes to `.git`. Local Git review was set up in a separate checkout. No source has been pushed or published. |
| Source inventory | Review [all 153 staged paths](release-inventory.txt). The set contains 67 frontend, 55 backend, 20 documentation and image, eight root, two example, and one workflow file. Exclusions cover live environment files, keys, virtual environments, package installs, local databases, archives, uploads, backups, reports, caches and browser evidence. The five Phase 6 captures show the synthetic demo. |
| Publication scan | Zero findings across 153 Git index entries and 42 production build files. The scanner checks path exclusions, common signatures and exact configured credentials using the private local environment in memory. The five allowlisted captures were reviewed visually and checked for PNG metadata. Three known synthetic database fixtures have file-scoped exceptions. |
| Runtime isolation | The original Windows environment and global packages are preserved. The clean Windows baseline contains 33 runtime distributions. Soup Sieve, Beautiful Soup and Wikipedia are outside it. Starlette is explicitly declared. HTTPX serves application timeout and provider transport handling. Test tools, Ruff and the optional AI SDK have separate manifests. |
| Windows Python advisories | `pip check` passed. The user ran pip-audit 2.10.1 in an isolated tool environment against the exact runtime-only freeze with `--no-deps --disable-pip`. Result **No known vulnerabilities found**. Hash warnings were recommendations. |
| Linux runtime and advisories | [The exact lock](../backend/requirements-linux.lock) pins 32 distributions for CPython 3.13 on Linux x86-64. All 35 wheel hashes matched cached PyPI index records, and 24 cached universal wheel files matched their recorded hashes. Windows-only `tzdata` is omitted. Render and CI pin Python 3.13.18. WSL access was denied and no Linux Docker engine was available. PyPI DNS blocked wheel downloads and a strict advisory query of the lock’s 32 versions. Native installation, `pip check`, the binary driver smoke and advisory verification remain pending. |
| Ruff | Pinned Ruff 0.15.12 was unavailable in the local cache and PyPI DNS was unavailable. The Linux workflow includes Ruff as a release gate. |
| npm | The earlier user-run full and production-only audits each reported zero vulnerabilities. This phase reproduced `npm ci` on Windows from the committed lockfile in an isolated directory using the existing npm cache. The pinned Node 22.24.0 Linux install and refreshed advisory checks are CI gates. |
| Regression | 77 backend tests, 12 frontend units, 29 existing Chromium scenarios and one restricted-release Chromium smoke passed. TypeScript, ESLint and the production build passed. Initial minified JavaScript including the preloaded runtime was **250,817 bytes** in the restricted build, up 4 bytes from Phase 9. The existing toolchain warnings remain. |
| Readiness and restart | A disposable database migrated to `0002` and passed schema comparison. The local workspace smoke verified 20 pinned components and 20 relationships, scoped ownership, sessions, reports and Local evidence. Synthetic logs and incident state persisted after restart. No live migration was run. |
| Registration | Proposed `REGISTRATION_MODE=disabled` uniformly denies signup before account lookup. Existing login and bounded demo are available. The Medium enumeration finding is mitigated in disabled mode and remains applicable in open mode. Hosted approval and verification are pending. |
| Render | Prepared a Free Singapore service, single worker, locked install, exact schema readiness and an authenticated Pages trust boundary. Hosted cold starts, restart behavior and request capacity remain unverified. |
| Pages | Prepared Node 22.24.0, same-origin API routing, exact Render and Pages origins, encrypted proxy secret, scoped cookies and no-store API responses. Local tests covered denial, unavailable upstream, request cancellation and a simulated non-JSON quota error. Hosted Fail closed, actual edge IP attribution, security headers and HTTPS remain pending. |
| Neon | Phase 8 verified pooled/direct TLS, revision `0002`, 15 app tables, three valid indexes and persisted ownership isolation. The local configuration identifies Singapore and TLS mode `require`. Verify the approved target, hostname validation, distinct roles, permissions, restore settings and free capacity before deployment. |
| CI | The `linux-runtime` and `browser-and-publication` jobs are configured for private publication. Both must succeed for the exact deployment commit. CI has not run on GitHub yet. Render and Pages deployment are manual gates. |
| External providers | GitHub’s hardened anonymous Phase 8 import recorded 466 components and 249 dependency relationships. Hosted ingestion quota and any actual authorized PR workflow remain unverified. Gemini remains disabled and Local evidence was verified. |
| Hosting URLs | Pending deployment approval. There is no hosted verification evidence. |

## Publication and rollout

The release candidate is reviewed before upload. Approve Phase 10B explicitly to publish it to the existing private repository. Phase 10C requires separate approval for the signup configuration, free hosting resources and the exact Neon target. Confirm signed-in provider quotas and any billing or overage settings before activation. Keep account privileges and database backups private.

If the original folder will serve as the primary Git checkout, use normal Windows PowerShell to initialize it, review exclusions, stage and rescan the exact blobs before the first commit. The separate review checkout provides a local copy of the candidate. The [deployment runbook](deployment.md) covers migrations and rollback, and the [release checklist](release-checklist.md) records the hosted verification required before portfolio sharing.

## Files changed in this phase

| Area | Paths |
| --- | --- |
| Publication and providers | `.gitignore`, `.env.example`, `.python-version`, `.github/workflows/verify.yml`, `render.yaml`, `frontend/.node-version`, `frontend/functions/api/[[path]].js`, `frontend/public/_routes.json` |
| API, database and dependencies | `backend/alembic/env.py`, `backend/app/api/accounts.py`, `backend/app/api/common.py`, `backend/app/config.py`, `backend/app/database.py`, `backend/app/main.py`, `backend/requirements.txt`, `backend/requirements-dev.txt`, `backend/requirements-test.txt`, `backend/requirements-linux.lock` |
| Operator tools and tests | `backend/scripts/check_postgres.py`, `backend/scripts/check_publication.py`, `backend/scripts/provision_developer.py`, `backend/scripts/verify_chromium.py`, `backend/tests/test_api.py`, `backend/tests/test_provider_integrations.py`, `frontend/tests/pages-proxy.test.mjs`, `frontend/tests/restricted-release.mjs` |
| Frontend | `frontend/src/Account.tsx`, `frontend/src/Landing.tsx`, `frontend/src/Repositories.tsx`, `frontend/src/Workspace.tsx`, `frontend/src/main.tsx`. The initial Git check also removed trailing blank lines in `frontend/src/LogRow.tsx` and `frontend/src/style.css`. |
| Documentation | `README.md`, `IMPLEMENTATION_STATUS.md`, `docs/deployment.md`, `docs/limitations.md`, `docs/live-provider-verification.md`, `docs/release-checklist.md`, `docs/release-inventory.txt`, `docs/release-verification.md`, `docs/security-audit.md`, `docs/threat-model.md` |
