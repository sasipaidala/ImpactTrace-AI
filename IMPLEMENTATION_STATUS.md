# ImpactTrace AI implementation report

## Submission baseline

The hosted production baseline remains available in local evidence mode. The staged candidate adds restricted Gemini eligibility and the Pages preview-origin fix. See the [current hosted acceptance record](docs/release-readiness.md).

## Context-aware Gemini workbench

What-if omits sampled unresolved references from Gemini evidence. A Python edit with an unchanged syntax tree stays in Local Evidence Mode. Older or unsupported-language simulations also stay local when no structural or dependency changes were recorded. The deterministic diff and impact estimate remain visible.

The contextual workbench resolves selection identifiers against the authorized snapshot before generating. It shares the existing consent, country, eligibility and quota checks. It sends anonymous typed evidence, leaves source, diffs and raw logs in the application, and rechecks public GitHub visibility before generating. Report authors can opt in to including saved eligible interpretations with their evidence references in the existing vector PDFs. Source-level context is limited to bounded static analysis and graph evidence. Fresh runtime behavior, technical root causes and exact implementation logic still require verification.

The previously identified staging credential exposure is an accepted outstanding risk. Existing staging and production credentials are retained by operator instruction. The key value is excluded from this record.

## PDF runtime dependency reduction

Report exports use the built-in vector PDF writer for text, pagination, and bar charts. Downloads retain the existing report types, snapshot evidence, redaction and access checks. Neither ReportLab nor Pillow is required. The AI runtime retains the existing hash-locked charset-normalizer pin for Requests.


## Phase 13.3 restricted Gemini eligibility

The provider boundary now requires an authenticated, verified, operator-approved developer, trusted eligible geography, current adult and professional consent and explicit request permission. Deferred imports remain static. The application retains deterministic evidence on denial and failure. Migration `0006` adds consent and durable quota accounting. Production Gemini remains disabled. [Phase 13.3 runbook and limitations](docs/gemini-runtime.md)

## Phase 13.2 Gemini runtime

The separate local review branch adds an optional hash-locked Linux Gemini runtime and secretless native CI. The base lock, hosted Blueprint, auth and Alembic `0005` are preserved. Windows verified the 47 target wheel digests and dependency closure and passed the application smoke on disposable PostgreSQL over TLS. Native Linux CI and audience eligibility remain activation gates. Production Gemini is disabled. [Phase 13.2 install, activation safeguards and verification](docs/gemini-runtime.md)

## Workflow Architect visual and semantic refinement

The graph canvas now presents typed cards, compact graph controls, cited decisions and uncertainty, grouped system modules, a resizable inspector and improved static playback. Analytics use recorded component kinds, file coverage and dependency concentration. Gemini's versioned evidence contract includes bounded semantic categories and validates step references without transmitting source or literals. Alembic remains at `0005`. Local verification passed 146 backend, 14 frontend unit and 57 Chromium tests plus the restricted-signup smoke. Five public repositories imported successfully. The live synthetic interpretation returned three grounded step explanations and required one generation request. See the [Workflow Architect guide](docs/workflow-architect.md).

## Intelligent Workflow Architect

Static workflow candidates are produced by repository scans and stored with the immutable snapshot. The Workbench includes diagram projections, playback, source inspection, graph metrics and report links. Eligible GitHub scans can request Gemini with explicit consent. Migration `0005` stores validated interpretations. Disposable SQLite and PostgreSQL upgrades passed. The confirmed-Free live request returned a validated interpretation and the repeat request used its persisted cache. See the [workflow capability and verification guide](docs/workflow-architect.md) for partial capabilities and acceptance commands.

## Password recovery and release audit

Recovered the standalone Windows candidate on `enhancement/intelligence-closure` at `08859855ba8dec48918ea831cdab9a312e6e7f75`. Verified `backups/pre-password-recovery.bundle` and copied the four interrupted recovery files byte-for-byte to the ignored `backups/password-recovery-interrupted` checkpoint. The historical `checkpoint/pre-email-otp` branch still exists.

The login and recovery routes now use the same authentication layout and six-tile OTP input. Revision `0004` adds recovery records. Recovery supports verified, active, non-demo developer accounts while public signup is closed. Legacy, disabled, administrative and demo accounts use the same public challenge without sending recovery mail. Reset completion changes the hash and revokes sessions in one transaction. Live Brevo accepted the recovery email. Inbox code verification, new-password sign-in, old-session rejection and separate change-notice receipt passed on disposable SQLite. PostgreSQL 17.12 over local TLS passed fresh migration, upgrade from 0003, legacy preservation and concurrent recovery.

Review has covered recovery, registration, login, refresh, the session and account models, and the production schema gate. The connected public GitHub import, PR comparison, registry and advisory smoke passed on the audited backend. See the [release-readiness report](docs/release-readiness.md) for covered routes, unresolved findings and the native Linux and hosted checks still pending. The Windows runtime is `D:/ImpactTrace-AI/backend/.venv-clean/Scripts/python.exe`.


## Email OTP registration

Release base `e547beaf908657be68c81b2619fe12ef647ad5ed` is preserved at `checkpoint/pre-email-otp`. New signups use six-digit email proof, persistent delivery limits and an atomic account insert. Verification leaves the account ready for sign-in. Existing users retain access in legacy status with no verification timestamp. Public production signup remains disabled. The OTP screen uses an accessible native numeric field and independently implemented 2D optical tiles. Only a successful verification response triggers fusion.

On Windows, backend pytest passed 126 cases with one existing Starlette TestClient warning. The frontend unit suite passed 13 cases, Chromium passed 53 scenarios, and the restricted-registration smoke passed. TypeScript, ESLint, both frontend builds, pip check and the native parser ABI smoke passed. Fresh disposable SQLite and an upgrade from `0002` reached `0003` with no Alembic drift. PostgreSQL offline SQL generation passed. The staged credential scan found zero findings across 221 tracked entries and 56 build assets. Brevo delivery was mocked. Real inbox receipt and the disposable PostgreSQL upgrade remain pending. Ruff is absent from the local runtime and remains in the Linux CI gate. No runtime dependencies changed.

See [authentication](docs/authentication.md) for limits, configuration, the migration policy and the approved inbox test, or review the [dark tiles](docs/screenshots/intelligence/otp-dark.png), [mobile light tiles](docs/screenshots/intelligence/otp-light.png) and [verified capsule](docs/screenshots/intelligence/otp-verified.png). The screenshots use synthetic verification data.

## Previous release preparation

The 14 December 2026 connected Windows report confirms live GitHub freshness and metadata, Java workspace and PR #190 verification, C workspace verification, and PyPI, npm, Maven Central and OSV responses. The C++ argparse repository correctly returned HTTP 422 for an oversized source file. See [connected results](docs/intelligence-verification.md#current-verification-status) for counts and limits.

The live synthetic application checks for architecture, dependency updates, change impact and source review passed with `gemini-3.1-flash-lite` as the configured, requested and serving model. The operator reported Free tier quota and no paid billing or overage. Local Gemini acceptance can use disposable SQLite. Production Gemini stays disabled.

The operator reported clean Ruff, full and production-only frontend npm audits, backend npm audit and strict Python requirements audit. The release preparation reran pytest after the two lint corrections and recorded 115 passed, with one non-fatal Starlette TestClient warning about HTTPX compatibility. After normalizing indentation in the preserved Ruff correction, the targeted native, health and review suites passed 29 tests. The Windows grammar ABI smoke and pip check passed. The credential scan found zero findings across 209 staged entries and 55 production assets. Disposable SQLite migrated to `0002` and Alembic reported no schema drift. No dependency upgrade was made. The prior 12 frontend unit tests, 50 Chromium scenarios and restricted-registration smoke remain the frontend baseline.

Native Linux CI, enabled local interactive acceptance, production Gemini activation and hosted verification remain separate gates. The restricted environment still cannot resolve GitHub's API, so a replacement live C++ import was deferred. The original source limits, native parser CI gate and provider budgets are unchanged.

## Previous development closure

Recovered interrupted native-language work in `checkpoint/native-integration-recovery` at `1f88e671c340aacb39b890f5061e70f9c993e4ee`. The previous verified checkpoint, protected published main and original development directory were preserved.

Java, C and C++ use the pinned native grammars alongside Python, JavaScript, TypeScript, JSX and TSX. Code Explorer now supports an approved-source review with a read-only Monaco comparison and explicit static What-if handoff. The hybrid probe uses the actual application route on disposable SQLite. The production lock and CI verify native binaries before release, and no hosted state was changed.

The session could not resolve GitHub, Google, PyPI, npm, Maven Central or OSV API hosts. GitHub connector reads independently verified the public Spring guide revision and existing PR 190 changed files, but the application’s connected import and comparison still require the normal PowerShell check. Gemini remains disabled. Native Linux execution and connected audits are pending. See the [connected verification commands](docs/intelligence-verification.md), [language limits](docs/language-capabilities.md) and [native runtime evidence](docs/native-runtime.md).

### Final local verification

- The complete run passed 115 backend pytest cases, 12 frontend unit tests, 50 Chromium scenarios and one restricted-registration smoke, for 178 automated checks. TypeScript, ESLint, both production builds and pip check passed.
- The live loopback ZIP smoke also passed registration, login, authenticated refresh across restart, logout, ownership, deterministic architecture and analyses, persistent incidents, and PDF generation. Three additional native GitHub ingestion fixtures passed against controlled archive responses. These tests do not establish live GitHub app connectivity.
- The Gemini application entry point passed with a controlled provider response. The real configured key was available to SDK initialization and model discovery failed at DNS. No live serving model, free quota or generated result was verified. The production runtime keeps Gemini disabled.
- The landing graph filled the panel at desktop and mobile sizes and in Chromium fullscreen. Fit View, panning, zoom, selection and fullscreen exit passed. The architecture regression also covered Grid, Hierarchy, evidence and minimap. The [before screenshot](docs/screenshots/intelligence/ripple-before.png) recreates the previous fixed-height CSS for a like-for-like comparison. See the [corrected panel](docs/screenshots/intelligence/ripple-after.png) and [fullscreen capture](docs/screenshots/intelligence/ripple-fullscreen.png).
- The credential scan passed against the staged tree and restricted build. Both npm audit modes failed at DNS. Ruff and pip-audit were unavailable in the local environment. Connected CI must finish these audits and native Linux execution. Disposable SQLite upgraded to `0002` and matched the ORM metadata.
- HTML entry JavaScript stayed at 255,706 bytes. See [local performance conditions and measurements](docs/performance.md). No push, merge, publication, deployment, paid billing change or live database write occurred.

## Previous local intelligence candidate

The reviewed Git checkout recovered a clean tree at `fc82a61eead2c10ee298e155a86d8593e5504438`. The `checkpoint/pre-intelligence-recovery` branch preserves it. The older 135-check checkpoint was `8c50143`. The recovered candidate recorded 146 checks and the recovery reran 86 backend tests and 12 frontend unit tests. The original development directory had no Git metadata and was left intact.

- Architecture Intelligence uses React Flow with the custom minimap and source evidence. The landing example runs a 2D dependency trace with GSAP playback and a reduced-motion option. Rendering code, spatial-only controls and obsolete artifacts were removed. The lockfile drops four direct and fifty additional frontend packages. Both themes and workspace optics remain.
- Python AST and the TypeScript parser remain the verified adapters for Python, JS, JSX, TS and TSX. Static FastAPI links use supported literal fetch and Axios contracts. Unsupported languages are reported as skipped. Tree-sitter, Java, C and C++ analysis remain unimplemented. See the [capability matrix](docs/language-capabilities.md).
- Repository Health provides a static roadmap, GitHub freshness and separate verification tabs. Explicit GitHub verification reads a ref, comparison, commit history, tags, releases, PRs, commit statuses and check runs where available. Reanalysis requests a new scan through the existing GitHub import flow.
- Root npm and Python manifests are recorded as immutable snapshot metadata. PyPI and npm lookups provide retrieved metadata and OSV matches known versions. A manifest pin and resolved package version have distinct fields. Unsupported registries and transitives remain pending.
- Gemini can generate separately labeled, structured observations from allowlisted anonymous facts. The Engineering Assistant keeps its local answer and can attach semantic observations once activated. Selected source review, generated code comparisons and full private-source semantics remain pending. Combined PDF reports include the retrieved intelligence available at generation time.
- Google SDK model discovery and GitHub reads failed to resolve hosts during the live attempts. npm and OSV verification was unavailable. No live Gemini generation was verified. AI remains disabled. Native Linux, connected audits and hosting remain unverified. See [provider verification](docs/intelligence-verification.md).
- Disposable SQLite schema upgraded and checked clean at head `0002`. No migration was added and no live database was touched.

## Local verification results

- 156 checks passed across 96 pytest cases, 12 frontend unit cases, 47 Chromium scenarios and one restricted-registration smoke. The Repository Health and reduced-motion landing scenarios also passed on the final rebuilt frontend.
- TypeScript, ESLint, open and restricted Vite builds, pip check, disposable Alembic upgrade and schema comparison, and Git diff checks passed. The credential scan reported zero findings across 192 Git index entries and 51 production build files.
- Current initial JavaScript is 255,706 bytes, the same as the recovered baseline. The previous 896,182-byte deferred renderer is absent. The local browser sampled 212 ms for dependency readiness, compared with 263–269 ms on the recovered checkpoint, and 16.8 ms p95 for the minimap. See [measurements and caveats](docs/performance.md).
- Ruff and pip-audit could not be installed in the session. All three npm audit attempts failed at registry DNS. Native Linux execution and hosted verification remain pending. The branch has no connected provider success, paid changes, publication, merge, database write or deployment.

## Initial language checkpoint (historical)

The local enhancement branch adds bounded JS, JSX, TS and TSX syntax parsing with the pinned TypeScript 5.9.3 parser in a subprocess. Python retains AST identifiers. The first checkpoint passed 83 backend tests and frontend type checking. New deployments require Node and the backend npm lock. No schema changes. Spatial integration and complete regression remain pending.

## Previous unified checkpoint

Phase 10B.2A.2 is ready for local review on `ui/unified-architecture`. Architecture Intelligence now combines all graph modes, legacy dependency links and both reports. One optical lens follows sidebar navigation. A scan completion race was corrected. All 135 automated checks passed locally. Fresh npm and Python advisory audits and Ruff still require a connected environment. See the [review guide, inventory and benchmark results](docs/unified-review.md). No publication or deployment. Multi-language and cinematic phases await separate approval.

## Previous optics checkpoint

Phase 10B.2A.1 is ready for local review on `ui/neon-obsidian-optics`. Neon Obsidian replaces the green dark palette. Platinum Mocha remains available. Liquid selectors, file transfers, job indicators and explicit deletion confirmations use real application state. All 129 local automated checks passed across isolated runs. Fresh registry audits and Ruff are still blocked. See the [review guide, measurements, inventory and limitations](docs/optics-review.md). No push, deployment, new analysis language or 3D work.

## Previous UI checkpoint

Phase 10B.2A is available for local theme review on `ui/living-architecture-2a`. Obsidian Forest and Platinum Mocha cover the public routes, workspace, graphs, minimaps, charts and Monaco. The 123 local automated checks passed. Fresh npm and Python audits and Ruff remain blocked by local tooling and network access. See the [review instructions, file inventory, measurements and limitations](docs/theme-review.md). Manual approval is pending. No 3D implementation or deployment has started.

## Phase 10B private release

Private main at `adedd2172ec42b1ab640aac517c6c4fe96af8fd5` passed [both CI jobs](https://github.com/sasipaidala/ImpactTrace-AI/actions/runs/48796573735). That result applies to the approved baseline only.

## Phase 10A preparation checkpoint

Phase 10A prepares the private release candidate. The user reported zero known vulnerabilities from the exact clean Windows Python runtime audit. The Linux lock, signup and proxy controls, and release workflow are prepared. The [release verification report](docs/release-verification.md) tracks the remaining native Linux, publication and hosting evidence. Phase 8 verified Neon persistence at revision `0002`. The Engineering Assistant uses Local evidence with `ENABLE_AI=false`.

## Phase 10A release preparation

- The private rollback archive was encrypted and all 182 entries matched the pre-change source files after decryption. GitHub confirmed the destination is private and has no branches. The original workspace blocked Git metadata writes; a separate Git checkout is used for local review. No source was published.
- Production defaults to disabled signup with login and the public demo available. Pages authenticates to Render with a server-side shared secret and forwards the platform client address. Render rejects unauthenticated direct API access and checks schema revision before readiness or recovery.
- The deployment uses a hashed Linux x86-64 runtime lock and separate tooling inputs. Linux CI, hosted settings, and the rollout itself have independent gates in the [release checklist](docs/release-checklist.md).

## Phase 9 final security closure

- The user completed both npm audits in Windows PowerShell with zero findings. Their isolated pip-audit 2.10.1 run flagged Soup Sieve 3.0.4 for CVE-2026-126190. The original `.venv` inherited it through the workstation's Wikipedia and Beautiful Soup installations. Source and requirements review showed no application dependency on that chain.
- A separate Python 3.13.2 `.venv-clean` installed all 33 runtime packages without the unrelated global dependency chain. `pip check` passed. The original Phase 9 backend suite passed all 73 tests. A runtime-only smoke verified startup, authentication, repository analysis, PDF, persistence and Local evidence. The subsequent user-run exact Windows audit found zero known vulnerabilities.
- The user verified the hardened anonymous GitHub import with 466 components and 249 dependencies in disposable SQLite. Script and endpoint inspection confirmed the operator token was outside the request path. Pinned source, architecture, impact, simulation, Local evidence, ownership, login, reports, history, settings, refresh and logout passed. Live PR analysis was skipped.
- The final regression run passed 112 tests, including 73 backend, 10 frontend unit and 29 Chromium scenarios. All Chromium tests passed on their first attempt using the clean backend, so the earlier demo timeout did not recur. TypeScript, ESLint and Vite build passed. Initial JavaScript remained 250,813 bytes.
- Phase 9 recorded a Medium finding for immediate open signup. Phase 10A prepared backend-enforced closed signup for approval before activation. The finding remains applicable in open mode.

## Phase 9 application security and hardening

- Local review confirmed seven findings. Five Medium findings and one Low finding were remediated. Immediate registration still reveals duplicate email addresses by outcome. Two conditional risks were also hardened, including shared GitHub credential authority. No Critical or High vulnerability was confirmed. User-facing GitHub requests now use anonymous access or the request's own token, and archive redirects bind to the pinned repository and revision.
- The backend ownership matrix covered anonymous access, two developer accounts, an isolated demo and administrator permissions. Protected reads, changes, deletions, CSV, JSON and PDF exports, assistant evidence and parent-child report IDs stayed within their authorized scopes. Password changes and sign-out revoked the expected sessions. Browser checks verified cross-tab clearance, scoped cookies, session recovery and Local evidence.
- Bounded upload and ZIP metadata handling, applied limits for demo accounts, scan jobs and retained results, and corrected redaction of structured logs. Production configuration now requires HTTPS origins and PostgreSQL TLS. Local Chromium exercised the Pages CSP with Monaco workers, React Flow, both minimaps, charts, motion, responsive layouts and themes.
- Disposable migration and schema comparison passed at `0002`. A local restart smoke passed with 20 pinned components and 20 relationships. Phase 8 records and provider credentials were preserved. No Git metadata was present. A temporary source-only rollback archive was made before edits.

| Check | Phase 9 result |
| --- | --- |
| Backend pytest and frontend units | 73 backend and 10 frontend passed. |
| Chromium | All 29 scenarios passed across the suite and a targeted rerun. One existing demo-onboarding scenario timed out initially and passed on rerun. |
| TypeScript, ESLint and production build | Passed. Initial JavaScript including preload is 250,813 bytes, up 1,022 bytes. Existing toolchain warnings remain. |
| Dependency checks | Python `pip check` passed. The user's final PowerShell checks supersede the initial registry failures. See [Phase 9 final security closure](#phase-9-final-security-closure) for the original and clean Python audit outcomes. |
| Publication scan | No configured credentials were detected outside the root environment in the files checked. The four signature matches were synthetic fixtures. No build source maps were generated. |

Phase 10 requires the outstanding checks above. Live PR analysis remains outside the local results.

## Phase 8 live provider validation and integration recovery

- The user verified application ingestion of `Srihari20014/QR-Code-and-Digital-Business-Card-Generator` into disposable SQLite. The pinned snapshot contained 466 components and 249 dependency relationships. AST architecture, source navigation, impact, simulation, Local evidence, PDF generation, history and session workflows passed. Live PR analysis was skipped because no authorized PR was supplied.
- The user's Neon checks confirmed pooled and direct TLS connections, revision `0002` at head, all 15 tables, ORM compatibility and all three valid supporting indexes. Two isolated synthetic accounts verified persistence and ownership isolation, including logs and incident state across a process restart. Query plans used sequential scans. No live index speedup was measured.
- Gemini returned the expected direct reply from `gemini-3.8-flash`. The adapter returned upstream HTTP 503 and later HTTP 504, and its full live workspace check has yet to run. `ENABLE_AI=false` remains configured. Controlled tests verify that failed calls use Local evidence and that ranked references are restricted to the existing snapshot. Dependency analysis and risk scoring remain deterministic.
- The closure run passed 94 automated tests, including all 93 existing cases and one new controlled HTTP 504 case. The totals were 57 backend, 9 frontend unit and 28 Chromium tests. TypeScript, ESLint and the production build passed. Initial JavaScript is 249,791 bytes including the preloaded runtime. The user reported zero vulnerabilities in full and production-only npm audits. `pip check` passed. Python advisory auditing is deferred to Phase 9.

## Phase 7 performance optimization

- The HTML entry and preloaded JavaScript decreased from 608,522 to 249,791 bytes. The landing page, account screens and engineering routes load on demand. Graph, chart, and editor code stays outside the entry. The interactive landing preview still loads React Flow when it renders.
- Architecture and Dependencies reuse graph layouts and node presentation across unrelated updates. Minimap pan and zoom update the viewport outline independently of the SVG cards and connections. The original labels, type markers, routing, gestures and responsive controls passed Chromium checks.
- Code Explorer begins loading the local editor while it fetches the selected file. The Simulator owns and disposes its two models after detaching them from the diff widget. Recharts memoizes chart inputs, batches resize refreshes and builds chart tables on disclosure. CSS runs the sidebar and drawer transitions, while Motion retains page and control feedback and respects reduced-motion preferences.
- Workspace reads deduplicate architecture, source and repository branch requests in a bounded memory cache scoped to the current browser session and exact resource path. Repository writes clear cached reads, and PR analysis invalidates graph responses that include commit metadata. Errors and mutable incident, log and analysis data follow the regular API paths. The API retains its ownership checks and `Cache-Control: no-store`.
- The repository list batches snapshot and latest-job queries. The overview and history avoid redundant reads, and scan jobs persist snapshot rows in batches. Incident ingestion fetches aggregate counts and bounded samples together and reuses the snapshot's correlation index. Alembic revision `0002` adds three supporting indexes. Existing PostgreSQL pool settings were reviewed using the code and local results. See [the performance report](docs/performance.md).

| Check | Phase 7 result |
| --- | --- |
| Backend and frontend unit tests | 33 backend and 9 frontend passed, including all 7 existing frontend tests. |
| Chromium | All 27 existing scenarios passed on four isolated local previews. |
| TypeScript, ESLint, production build | Passed. The deferred Monaco chunk and dependency directives still produce build warnings. |
| Database migration | SQLite upgrade and schema check passed on a disposable database. PostgreSQL migration SQL was generated offline. Live Neon was untouched. |
| npm audits | Both commands ran and failed at npm registry DNS resolution. No vulnerability results were available for this run. |
| Configuration | `ENABLE_AI=false` was confirmed. The local evidence-based assistant passed the browser test. |

## Phase 6 Dependency Explorer minimap correction

- Both routes already used `GraphMiniMap`. The Dependency Explorer opened its 20-symbol demo graph in a tall Hierarchy. Its view box was 944 graph units tall, so miniature cards measured about 27 × 10 px on desktop. That fell below the old 48 × 18 px label threshold, and scaled borders and arrows were faint.
- Dependencies now opens the existing Grid layout, with Hierarchy still available. The shared minimap admits a compact single-line label, then omits names when projected cards get too small. It preserves actual node positions, card surfaces, type indicators, selected-node styling and routed arrows. Outlines and edges remain visible as the graph scales, with dashes for inferred relationships. The default panel remains 320 px on desktop and 232 px on mobile. All 20 symbol cards and all 20 API relationships rendered in both captures. Architecture keeps its Hierarchy default, with all seven module names and desktop type labels visible in the regression capture.
- Visually compared both minimaps at 1440 × 1000. The Dependency Explorer before and after captures use the same revision and selected symbol. The change in layout is part of the correction. The mobile check uses a 390 × 844 touch viewport. Verified selection, collapse, expansion, keyboard zoom, viewport synchronization and color-scheme changes. The existing graph suite also covers touch and mouse dragging, pan, Fit View and Reset Layout.
- Reviewed every graph entry point. Overview, landing, impact, simulator and IncidentBrain preview recorded or generated demo relationships using the shared compact cards. Compact previews keep their own graph controls. The Pull Request Analyzer displays comparison and affected-component evidence in the evaluated Git revision. Its unavailable state is verified locally, with live GitHub imports pending.
- The Dependencies export opens the dependency report for the active revision. Selecting propagation evidence in Impact Analysis or What-If Simulator keeps the analysis snapshot in the Architecture link. The Engineering Assistant labels local results explicitly and preserves Gemini opt-in when available. `ENABLE_AI=false` and the DOMPurify 3.5.0 override were confirmed.

| Check | Latest result |
| --- | --- |
| Backend and frontend unit tests | 33 backend and 7 frontend passed. |
| Chromium | 27 passed. All 24 existing scenarios passed, plus three tests covering the corrected minimap and revision-specific evidence navigation and assistant labels. The 15-route checks covered 390, 768, 1024, 1440 and 1920 px. |
| Browser walkthrough | Reviewed live local application captures in dark and light and exercised system-theme changes. No unexpected console errors or failed requests appeared in the walkthrough. No document-level horizontal overflow appeared in the route checks. |
| TypeScript, ESLint, production build | Passed. Measured initial minified JavaScript including the preloaded runtime at 608.23 kB before this correction and 608.51 kB afterward, an increase of 0.28 kB. The final total is 1.14 kB below the earlier 609.65 kB report. Monaco, the local worker, Recharts and Motion feature loading remain deferred. Existing build warnings remain visible. |
| npm audits | Both full and production-only audits reported zero vulnerabilities. |

| Screenshot | Evidence |
| --- | --- |
| Dependency Explorer | Before, [desktop after](docs/screenshots/phase6/dependency-minimap-after.png), mobile after |
| Architecture comparison | Approved design regression |
| Public and dashboard | [Landing](docs/screenshots/phase6/landing-desktop-dark.png), Overview, Analytics |
| Engineering workflows | [Code Explorer](docs/screenshots/phase6/code-desktop-dark.png), What-If Simulator, Propagation map, [IncidentBrain](docs/screenshots/phase6/incidentbrain-desktop-dark.png), Engineering Assistant |

Changed `frontend/src/Architecture.tsx`, `frontend/src/GraphMiniMap.tsx`, `frontend/src/style.css`, `frontend/src/Changes.tsx`, `frontend/src/main.tsx` and `frontend/src/Intelligence.tsx`. Added `frontend/e2e/dependency-minimap.spec.mjs`, extended `frontend/e2e/phase6-ui.spec.mjs` and updated both status documents and screenshots.

## Phase 6 UI and UX refinement

- Unified typography, spacing, borders, theme colors, controls, filters, panels, chart tooltips and status states. Updated the sidebar, breadcrumbs, repository selectors and toolbar. Responsive layouts keep public navigation and workspace scope controls visible. Keyboard users can skip to the main content, navigate command search with arrow keys and return focus when the dialog closes. Theme controls follow live system changes.
- Reworked the landing hero, feature cards and workflow. The labeled checkout-service preview is generated by the backend's AST, impact and log engines from the bundled sample. Its architecture, affected components and traceback come from that sample. Selecting a node reveals the source location. The export reproduced byte-for-byte during verification.
- Added inline validation and focus feedback to registration, sign-in and repository import. ZIP intake shows file readiness and request progress, followed by the backend's scan stage and percentage. The Chromium flow registered, uploaded a ZIP, waited for a real analysis snapshot, signed out and verified the repository after signing back in.
- Refined Overview metrics, activity timestamps and analytics. Architecture and Dependencies retain the 320 px desktop and 232 px mobile minimap with selection, labels, arrows and collapse controls. Code Explorer opens an indexed source file by default when available. The shared panels, toolbars, forms and tables cover Impact Analysis, What-If Simulator, Pull Request Analyzer, Incidents, Logs, Assistant, Reports and Settings.
- Preserved Phase 5 recovery, data ownership, isolated demo sessions, and static-only repository analysis. `ENABLE_AI=false` was confirmed. The local evidence-based assistant remains available. No dependency or provider changes were required.

| Check | Verified result |
| --- | --- |
| Backend and frontend unit tests | 33 backend and 7 frontend passed. |
| Playwright Chromium | 24 passed across isolated previews. All 20 existing scenarios remained, with the landing graph assertions updated to check the analyzed demo. Four new tests cover responsive routes, keyboard interaction, theme and contrast, and account and ZIP onboarding. |
| Browser walkthrough | Checked all 15 workspace routes at 390, 768, 1024, 1440 and 1920 px and reviewed desktop and emulated mobile captures. No unexpected console errors, failed requests, or document-level horizontal overflow were observed in the recorded passes. |
| TypeScript, ESLint, production build | Passed. Initial minified JavaScript fell from 609.65 kB to 608.23 kB including the runtime. Assistant, Reports and Help load on demand in an 8.24 kB chunk. Monaco and Recharts remain deferred, and the Monaco worker remains local. Shared CSS rose from 57.35 kB to 65.04 kB before compression. Vite's chunk-size and dependency directive warnings remain. |
| npm audits | `npm audit` and `npm audit --omit=dev` both reported zero vulnerabilities. |

| Screen | Desktop dark | Emulated mobile light |
| --- | --- | --- |
| Landing | [Landing](docs/screenshots/phase6/landing-desktop-dark.png) | Landing |
| Overview and analytics | Overview, Analytics | Overview |
| Architecture | [Architecture](docs/screenshots/phase6/architecture-desktop-dark.png) | Architecture |
| Other workflows | [Code explorer](docs/screenshots/phase6/code-desktop-dark.png) | Registration, Incidents |

| Area | Modified files |
| --- | --- |
| Theme and workspace shell | `frontend/src/style.css`, `frontend/src/ui.tsx`, `frontend/src/main.tsx` |
| Landing and demo data | `frontend/src/Landing.tsx`, `frontend/src/landing-demo.json`, `backend/scripts/generate_landing_demo.py` |
| Account, onboarding and source workflows | `frontend/src/Account.tsx`, `frontend/src/WorkspaceStart.tsx`, `frontend/src/Architecture.tsx` |
| Browser tests | `frontend/e2e/phase6-ui.spec.mjs`, `frontend/e2e/phase4-graph.spec.mjs` |
| Evidence and status | `docs/screenshots/phase6/`, `IMPLEMENTATION_STATUS.md`, `docs/limitations.md` |

Remaining verification includes physical mobile devices, assistive technology, browsers beyond Chromium and live GitHub imports. The local run exercised the GitHub form and the full ZIP workflow.

## Phase 5 minimap and workspace reliability

- The default panel is 320 px wide on desktop and 232 px wide on mobile. The graph area is 156 px and 120 px tall, respectively. Enlarge restores the Phase 4 dimensions. Collapse leaves a compact control strip and remembers the last open size. The controls work with keyboard and touch. Visibility and size changes preserve the viewport and selection, and Fit View uses the space available in the current mode.
- The minimap continues to render the active graph's miniature cards, type indicators, routed arrows, and selection. Reviewed the 1440 × 1000 desktop capture and the 390 × 844 emulated mobile capture using the checkout-service demo hierarchy with `store.pricing` selected. All seven names are visible in both captures. The desktop view includes the secondary type labels. The walkthrough recorded no page errors or unexpected console errors.
- Session refresh used to classify every HTTP failure or network error as an expired session. A temporary failure now reaches the page's Retry action with the user and route intact. Opening a workspace URL during an outage also provides a Retry action and restores the same URL, including its query, when the API recovers. A refresh response of HTTP 401 still triggers sign-in when the refresh session has expired. No backend API or schema changes were needed.

| Check | Result |
| --- | --- |
| Backend and frontend unit tests | 33 backend and 7 frontend passed. |
| Chromium | 20 passed across two isolated local previews. All 16 existing tests passed, plus four covering the minimap controls and session recovery. The suite exercised desktop and touch selection, dragging, pan, zoom, viewport synchronization, Fit View and Reset Layout. React Flow, Monaco, Recharts and Motion regressions passed. |
| TypeScript, ESLint and production build | Passed. Initial minified JavaScript rose from 607.67 kB to 609.65 kB, including the preloaded runtime. The Recharts, Motion and Monaco chunks remain deferred. Vite reported chunk-size and dependency directive warnings. |
| npm audits | Full and production-only audits both reported zero vulnerabilities. The DOMPurify 3.5.0 override is still pinned. |
| Provider settings | `ENABLE_AI=false` was confirmed. The Gemini integration and local evidence fallback were preserved. |

| Area | Modified files |
| --- | --- |
| Minimap | `frontend/src/Architecture.tsx`, `frontend/src/GraphView.tsx`, `frontend/src/GraphMiniMap.tsx`, `frontend/src/style.css` |
| Session recovery | `frontend/src/api.ts`, `frontend/src/main.tsx` |
| Browser coverage | `frontend/e2e/minimap-replica.spec.mjs`, `frontend/e2e/session-recovery.spec.mjs` |
| Evidence and documentation | `docs/screenshots/phase5-minimap-default.png`, `docs/screenshots/phase5-minimap-mobile.png`, `IMPLEMENTATION_STATUS.md`, `docs/limitations.md` |

## Phase 4 minimap replica

- The original correction still painted each miniature card with a solid type color. Its separate connector renderer also simplified parallel links and paths. The SVG replica now uses the visible graph's positions and routed edges, plus the main graph's card content, theme surfaces, borders, type strips, sockets, and selection styling.
- Names remain visible for compact graphs at the reviewed desktop and mobile sizes. The type line drops first as cards shrink. At dense scales, the card shape, border, and color strip remain visible, and SVG tooltips retain node identity.
- The larger viewport remains clear of the main controls. Panning and zooming update the viewport outline. The miniature follows node dragging, graph filters, layout changes, Fit View, and Reset Layout. Selecting a miniature card centers the main viewport and updates component evidence.
- The before and after images use the same 1440 × 1000 viewport, hierarchy layout, demo snapshot and pricing selection. Reviewed the before capture, final dark capture, final light capture and 390 px mobile capture.
- Changed `frontend/src/GraphMiniMap.tsx`, `frontend/src/GraphView.tsx`, `frontend/src/graph-appearance.tsx`, `frontend/src/style.css` and `frontend/e2e/minimap-replica.spec.mjs`. Updated this report, the limitations and the screenshot evidence.

## Phase 4 Graph and Motion

- The blank view was the Architecture minimap. Its stock renderer drew uniformly colored module rectangles and the viewport mask. The overview now draws recorded connections, identifies nodes on hover, outlines the selected node and current viewport, and shows the selected identifier above the map. Pan, zoom and node selection remain connected to the main graph.
- Compact previews already had links and labels, but fit-to-view reduced landing labels to about 6 CSS pixels at 390 px. The narrow layout now uses two columns, with larger type and a taller canvas. The same label measured about 18 CSS pixels. Larger previews start with up to eight supplied nodes on narrow screens or twelve on desktop, with a control to show the rest.
- Right-side routing for same-column links keeps the reproduced pricing-to-validation edge clear of the Models node. The edge endpoints and dependency evidence are preserved. Dense graphs can still have crossings.
- Motion adds short entrances and feedback to page changes, desktop sidebar width, the touch drawer, metric cards, dialogs, disclosures, profile menu, toasts, loading and empty states, evidence, graph selection, and landing sections. Reduced motion uses immediate changes. Native dialog and disclosure behavior remains in place. Keyboard dismissal restores focus.
- The walkthrough found and verified a fix for Monaco disposing text models before detaching its diff editor. The editor and worker remain local and deferred. Recharts continues to load on demand.

| View | Before | After |
| --- | --- | --- |
| Architecture minimap | Desktop baseline | Final desktop, final mobile |
| Landing graph | Mobile baseline, desktop baseline | Mobile correction, desktop correction |
| Dashboard preview | Desktop baseline | Desktop correction, mobile preview |

Additional walkthrough captures cover the workspace, notification dialog, Code Explorer, simulator, impact preview, and incident investigation with its related graph.

### Phase 4 modified files

| Area | Files |
| --- | --- |
| Graph | `frontend/src/GraphView.tsx`, `frontend/src/GraphMiniMap.tsx` |
| Motion and UI | `frontend/src/workspace-motion.tsx`, `frontend/src/motion-features.ts`, `frontend/src/main.tsx`, `frontend/src/ui.tsx`, `frontend/src/style.css` |
| Workspace surfaces | `frontend/src/WorkspaceStart.tsx`, `frontend/src/Architecture.tsx`, `frontend/src/Landing.tsx`, `frontend/src/ChartCard.tsx`, `frontend/src/Incidents.tsx`, `frontend/src/MonacoEditors.tsx` |
| Tests | `frontend/e2e/phase4-graph.spec.mjs`, `frontend/e2e/phase4-motion.spec.mjs`, `frontend/e2e/monaco.spec.mjs` |
| Evidence and status | `docs/screenshots/phase4-*.png`, `IMPLEMENTATION_STATUS.md`, `docs/limitations.md` |

## Phase 3 Recharts analytics

| Workspace | Charts and data source |
| --- | --- |
| Overview | Component, change-risk and incident-severity distributions come from the existing overview response. Dependency types and architecture indicators use the selected graph. Recent activity counts timestamped overview entries by UTC day. |
| RepoMind | The recorded graph supplies component types, ranked incoming and outgoing relationships, module cycles, isolated modules, and measured AST complexity. |
| ImpactTrace | Saved analysis results supply direct and indirect reach, factors, affected types and propagation distances. The risk history uses up to 50 analyses for the selected snapshot and requires two distinct recorded times. |
| IncidentBrain | The filtered incident page supplies status and severity counts. The selected group's retained logs supply UTC-minute frequency and named services. The correlation chart shows observed timestamps and supplied deployment events in separate lanes. |

Chart data is derived from the existing owned API responses. No server endpoint or database schema change was needed. The demo workspace retains its data banner. Untimed observations are omitted from time buckets and reported in the chart caption. Missing complexity and service measurements use explicit unavailable states.

Recharts is loaded in a shared deferred chunk. The chart components use workspace theme colors, readable legends and data tables, and render without chart animation. The desktop graph regression scrolls its canvas into view before measuring raw pointer coordinates on the longer analytics page.

## Provider and dependency status

- Gemini text generation returned HTTP 503 for provider-reported high demand, per the user's integration update. `ENABLE_AI=false` was confirmed in the local configuration. The existing Gemini adapter and local evidence fallback remain available. Phase 4 verification used local analysis only.
- In Phase 4, both npm audits completed and reported zero vulnerabilities. Phase 3 executor audits had been blocked by npm registry DNS.

## Phase 2 Monaco Editor

- Code Explorer loads backend snapshot source in a read-only Python editor. Find, folding, go-to-line and the existing symbol picker work with line numbers and evidence highlights. File and symbol search, clipboard copy, GitHub source links and architecture links remain available.
- The simulator uses Monaco DiffEditor with an immutable original and an editable proposed model. Desktop uses side-by-side comparison and narrow layouts use the inline diff. Reset, undo, redo and copy operate on the proposed model. Edits clear the displayed analysis until the next submission.
- Monaco and the Python grammar, font and editor worker are bundled locally. Only the editor routes load the Monaco chunk. Both editors pick up the workspace's resolved dark, light or system theme.
- Simulation still submits `path` and `proposed` to the snapshot simulation API, with the 256 KiB source limit. The backend parses Python ASTs and compares source text. Chromium submitted a draft containing a top-level `raise RuntimeError`, received an impact result and confirmed that the snapshot source stayed identical.

## Neon connection configuration

The selected Neon branch now supplies the application's pooled `DATABASE_URL` and Alembic's `DIRECT_DATABASE_URL`. Both credentials are stored in the private project `.env`. The Render blueprint accepts the corresponding private environment variables.

Both URLs passed endpoint and TLS option validation. The previous read-only probes failed DNS resolution. The live connection and initial Alembic migration remain unverified.

| Capability | Implementation and evidence |
| --- | --- |
| React workspace | Landing, authentication, responsive navigation, dark/light/system preferences, command search, dashboard and all primary workflow screens. Production build and ESLint/TypeScript passed. |
| React Flow dependency map | Keyboard, mouse and touch select nodes and show their source evidence at the current snapshot revision. The canvas, nodes, edges and controls use the workspace theme. Fit View reserves space for the controls and minimap, and Reset layout restores dragged nodes. |
| Repository snapshots | Owned, immutable Python revisions, ZIP validation, persisted scan jobs and GitHub public/private intake. ZIP jobs and ownership ran against SQLite. GitHub integration used mocked upstream responses. |
| RepoMind | Python AST symbols, imports, aliases, calls, inheritance, route and database hints, graphs, evidence and module-cycle metrics. |
| ImpactTrace | Selected-file or symbol impact, diff upload, proposed source editing, bounded dependency paths and score factors. PR comparison pinned the base/head in an automated GitHub fixture. |
| IncidentBrain | UTF-8 text, traceback, CSV and JSON log parsing, redaction, grouping, UTC timelines, source matching, supplied deployments, incident status and commit overlap. |
| Engineering assistant | Local evidence retrieval works with AI disabled. Optional Gemini uses configured credentials and verified reference identifiers. |
| Reports and history | Persisted change records and downloadable architecture, dependency, change, PR, incident and combined PDFs. A local combined PDF was generated and validated. |
| Free-tier configuration | Render Blueprint, Alembic migration, Pages proxy and security headers, Neon setup guide and GitHub verification workflow. Cloud infrastructure is unprovisioned. |

## Verification performed

| Check | Result |
| --- | --- |
| Python tests | 33 passed with isolated SQLite and external AI disabled. Covers authentication, ownership, AST and impact analysis, incidents, reports and provider adapter tests. |
| Python syntax checks | Application, tests and migration compiled. |
| Frontend unit tests | 7 passed for graph layout, dashboard UTC aggregation, preservation of recorded zero values and Cloudflare proxy behavior. |
| Frontend lint and type checking | Passed. |
| Vite production bundle | Passed. Initial minified JavaScript is 607.67 kB (606.90 kB entry plus 0.77 kB preloaded runtime), up 5.58 kB from the first Phase 4 build. Motion features, Recharts and Monaco are deferred at 54.36 kB, 466.91 kB and 3,084.57 kB. Vite reported chunk-size and dependency directive warnings. |
| Playwright Chromium | 16 passed against the bundled UI and local SQLite API, including all 14 existing tests. The new replica tests cover visible miniature names, card styling, selected evidence, link styling, viewport interaction, dragging, reset, layout changes, filtering, light and dark themes, and mobile control placement. Fresh previews preserve the local authentication limit. |
| Browser walkthrough | Inspected the landing page, workspace routes and compact previews using local demo data. Desktop and a 390 px emulated mobile viewport were captured. The final pass reported zero browser errors and warnings, apart from the expected unauthenticated session probe. |
| npm audit | `npm audit` and `npm audit --omit=dev` both reported zero vulnerabilities. The DOMPurify 3.5.0 override remains pinned. |
| Live loopback smoke | Uvicorn served the bundled UI, health, demo login and overview. The demo snapshot returned seven Python files and 20 dependencies. |
| Chrome visual verification | Rendered the built landing UI from an offline copy, changed the illustration from Architecture to Change impact, and captured `docs/screenshots/landing.png`. |
| Analysis scale probe | A generated 300-file workload yielded 2,095 nodes, 2,093 edges and 2,093 reached dependents. Engine-only elapsed time was 0.20 seconds and peak process working set was 29.9 MiB on the Windows test host. Upload concurrency, production database and HTTP response memory require separate measurements. |

## Implementation decisions and remaining gaps

- Phase 7 exercised FastAPI, SQLite, NetworkX and the Alembic migration locally. PostgreSQL DDL generation succeeded offline. Live PostgreSQL connectivity and performance remain unverified.
- React Flow renders the dependency maps. Monaco handles Code Explorer and simulator editing. Python navigation uses the snapshot's recorded symbols and line numbers. Mobile verification used Chromium touch emulation.
- The minimap renders the displayed dependency edges. Parallel edges can overlap when the main graph gives them the same route. Crossings remain possible in tightly spaced layouts and after manual dragging. Grid layout and component filters offer alternate views.
- Live public/private GitHub and Gemini calls, Neon connectivity and infrastructure cold starts remain unverified. Optional email password reset and telemetry ingestion are pending.
- The Python requirements pin direct dependencies. A transitive Python lock and Ruff verification require package registry access. The npm dependencies are locked.
- See [known limitations](docs/limitations.md) for inference limits. See [security](docs/security.md) for handling sensitive inputs.

## Run or deploy

See [README.md](README.md) for exact Windows launch and test commands and [deployment.md](docs/deployment.md) for setup. Use `DATABASE_URL`, `JWT_SECRET_KEY`, `ALLOWED_ORIGINS` and `APP_ENV` for the hosted API. Enable the demo and optional AI separately. Set `API_UPSTREAM` on Pages. Select a supported free Gemini model and add `GEMINI_API_KEY` only if external explanations are enabled.

## Main project files

- `frontend/src` — dashboard, graph, simulator, code viewer, incidents, logs, assistant, reports, settings and public pages.
- `backend/app` — HTTP service, authorization, immutable snapshots, persisted jobs, analysis engines, integration adapters and report generation.
- `backend/tests`, `frontend/tests`, `frontend/e2e` — automated checks and browser specifications.
- `docs`, `examples`, `render.yaml`, `.github/workflows` and `frontend/functions` — documentation, demo fixture links, deployment and CI.

## GitHub public import hotfix

URL-only imports can use an explicitly enabled server-only credential with public read access.
The provider permission probe fails closed if the credential can enumerate a private repository.
Visibility is checked before using the short-lived public branch and commit cache. Public archives
use a pinned, credential-free codeload URL. Private repositories still require the caller's
repository-scoped read token. The patch uses the existing schema.

Read the rate-limit deadline from GitHub's response. Upstream throttling pauses calls for the
affected credential or anonymous host, and retries remain manual. Deploy with
GITHUB_PUBLIC_READS_ENABLED=true only when Render stores an approved public-read GITHUB_TOKEN.

## Monorepo analyzer regression

The analyzer resolves local absolute Python imports from supported workspace roots and
literal TypeScript aliases scoped to nested tsconfig.json files. FastAPI routes with
empty decorator paths can resolve through literal router mounts; complete paths are
shown when supported. Nested manifests record declarations and their source paths
independently of graph relationships. API Sequence explains missing or unsupported
request evidence. Existing snapshots retain their stored analysis.

Measured with pinned public revisions and the same analyzer limits:

| Repository | Files | Components before / after | Relationships before / after | Imports before / after | API routes before / after | Package declarations before / after |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HireTrack 5ac3dfe90214 | 47 | 384 / 386 | 179 / 615 | 0 / 207 | 39 / 41 | 0 / 27 |
| TaskFlow 90534213e8d6 | 22 | 81 / 81 | 74 / 74 | 33 / 33 | 9 / 9 | 0 / 26 |
| QR Generator 6a99e4a9f13c | 69 | 466 / 469 | 249 / 930 | 51 / 337 | 81 / 84 | 25 / 25 |

The local candidate imported all three revisions with authenticated GitHub API reads
into disposable SQLite. Each immediate repeat reused its snapshot with one REST call.
A fresh application session reloaded all snapshots and verified QR's saved impact,
simulation and PDF. QR's tested component had 27 direct and 25 indirect dependents.
Its function-rename simulation removed 27 links and preserved the original source.
HireTrack's two dynamic request references remain unsupported for API Sequence.

Release preparation keeps the existing GitHub hotfix, Gemini authorization, and
migration files. Production deployment and its schema are outside this analyzer change.

## 0006 analyzer release candidate

This branch carries analyzer checkpoint `1be7ce7` on top of the public GitHub
hotfix and the existing Gemini eligibility, consent, and quota controls.
The release audit checked import declarations, call sites, and target source
locations against the pinned HireTrack and QR Generator archives. HireTrack's
call view includes statically resolved JSX component references. They are
source references and do not establish runtime execution or HTTP traffic.
TaskFlow's import and call evidence was identical to the preceding 0006 candidate.

The staging database already uses revision `0006`. Production remains on its
separate hotfix at revision `0005` with Gemini disabled. The production upgrade
requires its own coordinated migration and deployment approval.

## Production 0006 closure

Production runs the verified analyzer candidate on Render and Cloudflare Pages.
The approved Neon upgrade preserved existing application data. Hosted acceptance
verified fresh analyses and snapshot reuse for HireTrack, QR Generator, and
TaskFlow. See the [production closure and recovery record](docs/production-0006-closure.md).

## Eligible developer Gemini rollout

The production candidate carries the staged authenticated public-evidence checks. The optional eligible-developer rollout removes per-account approval while preserving verified accounts, trusted geography, consent, and quota enforcement.
