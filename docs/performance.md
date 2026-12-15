# ImpactTrace AI Phase 7 performance

## Native and hybrid closure candidate

One local Chromium 159 production sample with disposable SQLite measured 1,174 ms to land on the dependency graph, 1,903 ms to overview, 253 ms to dependencies, 959 ms to source and 1,231 ms to the diff. Minimap zoom frame interval p95 was 16.8 ms. Before-scroll decoded JavaScript was 589,109 bytes. HTML entry scripts total 255,706 bytes, including the theme bootstrap and preloaded runtime. These are single-run browser observations and include waits and local system load. Hosted latency and live Gemini latency are unknown. The 11-file Java/C/C++ fixture produced 43 components and 18 edges. Nine local static import runs took 328.8 ms median, with a 285.3–336.9 ms range, including parser startup.

## Local intelligence candidate

A loopback Chromium 159 sample on Windows with temporary SQLite recorded 1,142 ms for landing graph readiness, 1,872 ms for overview, 212 ms for dependencies, and a 16.8 ms p95 during minimap zoom. Source and diff readiness took 1,113 ms and 1,129 ms. A single sample measured 588,943 decoded landing JavaScript bytes before scroll.

The earlier recovered checkpoint recorded 589,042 landing bytes and 263–269 ms dependency readiness in two samples. Both HTML entry totals were 255,706 bytes, including the theme bootstrap and preloaded runtime. The removed renderer had a separate 896,182-byte chunk. The measurements reflect browser waits and machine load. Current screenshots and these timings came from local builds with synthetic evidence.

On the 160-file, 640-component and 478-edge fixture, SQLite-backed architecture reads measured 19.072 ms median and 23.715 ms p95. AST scan measured 52.405 ms median and 58.716 ms p95. No hosted latency or provider response benchmark ran.

The figures below describe an earlier checkpoint. See the [implementation status](../IMPLEMENTATION_STATUS.md) for the current benchmark comparison, verification and connected checks still required.

Measured on 11 December 2026 on a Windows host with an Intel Core i5-1335U, Node 26.14.0, Vite 8.4.2, Chromium 159.0.8154.6 and Python 3.13.2. The backend benchmark used FastAPI, HTTPX 0.28.1, SQLite and NetworkX. Frontend and backend measurements use the checked-out Phase 6 baseline and the Phase 7 implementation. The browser comparison used both production bundles against the same Phase 7 API on fresh local SQLite previews to isolate the frontend changes.

## Frontend

| Production JavaScript | Phase 6 | Phase 7 |
| --- | ---: | ---: |
| HTML entry and statically preloaded runtime | 608.52 kB | 249.79 kB |
| Vite gzip estimate for those two files | 198.27 kB | 81.91 kB |
| Landing route through initial interactive graph and settled script requests | 662.90 kB | 577.49 kB |
| Shared deferred Recharts plot | 466.91 kB | 467.18 kB |
| Monaco shared core, viewer and simulator modules | 3,084.57 kB combined | 3,063.60 kB core, 15.18 kB viewer and 5.95 kB simulator |
| Monaco worker | 341.28 kB | 341.28 kB |

Entry sizes use on-disk bytes and decimal kB. The Phase 6 report rounded the Vite figures to 608.51 kB. The landing measurement counts decoded JavaScript Resource Timing bytes through 250 ms after the first interactive graph node appeared. Reloads start with a fresh Chromium context. Script body sizes exclude CSS, fonts and API responses.

The root entry loads the public page, account page or workspace on demand. The workspace loads tools by route. Architecture and Dependencies share a graph module. Account and Settings share form code, while Assistant, Reports and Help share the intelligence module. The landing route still transfers React Flow to provide its approved interactive demo. Deferred Monaco supplies the viewer and diff editor with a shared Python runtime and local worker.

### Browser workflow

The table reports medians across three 1440 × 1000 headless runs per build. Overview timing includes demo entry and the first visible chart. Dependencies timing ends when its minimap cards appear. Code timing ends when source lines appear. Simulator timing includes opening the comparison and applying the built-in sample edit. The minimap p95 uses 59 animation-frame intervals per run during wheel zoom. Heap figures capture the main renderer after forced garbage collection with a diff open, then after three diff mounts and unmounts. They exclude worker memory and are approximate.

| Measurement | Phase 6 | Phase 7 |
| --- | ---: | ---: |
| Cold landing graph ready | 348 ms | 586 ms |
| Demo Overview chart ready | 913 ms | 948 ms |
| First Dependencies minimap ready | 123 ms | 209 ms |
| Minimap zoom frame p95 | 16.7 ms | 16.8 ms |
| First Code Explorer source ready | 857 ms | 910 ms |
| Simulator diff ready with sample edit | 1,196 ms | 1,219 ms |
| Main renderer JS heap with open diff | 19.99 MiB | 19.65 MiB |
| Main renderer JS heap after diff cycles | 21.13 MiB | 20.29 MiB |
| Source GETs in navigation workflow | 15 | 4 |
| Overview GETs in navigation workflow | 2 | 1 |
| Total repository, architecture, source and overview GETs | 19 | 7 |

The HTML entry fell by 59.0%, and landing JavaScript through the interactive preview fell by 12.9%. Cold readiness medians increased on the final sampled run. Baseline landing runs ranged from 217 to 609 ms, and Phase 7 ranged from 482 to 587 ms. Minimap zoom frame timing was effectively flat. These local timings include browser scheduling and the first deferred import. They do not establish hosted or mobile-device latency.

### Phase 8 landing follow-up

Six paired Chromium runs used the current production preview at 1440 × 1000. Each cold run launched a new browser. Each warm run reloaded the same page after the first graph node appeared and the cold resource capture settled. Cold readiness was 558–662 ms with a 586 ms median. Same-page reloads were 386–429 ms with a 414 ms rounded median. Initial JavaScript was 249,791 bytes and the cold graph workflow transferred 577,489 decoded JavaScript bytes in every run.

The sampled request trace shows the entry arriving first. Landing and React Flow started at 162 and 163 ms respectively, while the Landing response finished at 176 ms. This shows one deferred import step after entry evaluation, with the graph and route chunks fetched together. The cold median repeated the Phase 7 result. A Phase 6 build was unavailable for a same-session comparison, so the measurement cannot attribute the entire Phase 6-to-7 difference to deferral. No frontend changes were made in Phase 8.

The request count covers landing, Overview, Dependencies and repeated Architecture-to-Code navigation. The workspace avoids an unscoped Overview request while it resolves the selected snapshot. Cached requests use the complete repository or snapshot resource path within one authenticated browser session. Successful responses stay eligible for 30 seconds with a 24-entry bound. Matching pending requests share a fetch. Retry bypasses settled cache entries. Sign-out, expired sessions and account or session replacement clear those entries. Repository writes and pull request analysis invalidate affected reads, including graph responses with updated commit metadata. The API retains its ownership checks and no-store HTTP headers.

React Flow reuses filtered graph and layout arrays, keeps stable presentation objects for unchanged nodes and deduplicates pending hierarchy visits. Minimap viewport changes update a separate outline, and collapsing the panel releases the SVG cards and edges. Monaco mounts two explicit simulator models and detaches them before disposal. Code Explorer can load the editor bundle in parallel with source data. Recharts stabilizes chart inputs, throttles responsive resize work and renders tables on disclosure. CSS handles the original sidebar and drawer transitions, and Motion retains the workspace reveal and interaction effects.

## Backend

The controlled fixture contains 12 owned repositories, 37 snapshots and a 160-file Python snapshot with 640 nodes and 478 edges. The JSONL reprocessing fixture contains 400 synthetic events across 40 incident groups. The scan benchmark covers enqueue, worker analysis and persistence in SQLite, including cleanup of its fixture rows. The reprocessing benchmark rolls back each sample. Each row has one warmup and 20 timed samples, except the persisted scan with eight samples. p95 uses nearest rank. API latency includes in-process request dispatch, authorization, SQL result materialization and JSON serialization. Statement counts come from SQLAlchemy cursor events.

| Operation | Median before → after | p95 before → after | SQL statements before → after |
| --- | ---: | ---: | ---: |
| Repository list | 8.429 → 7.843 ms | 9.802 → 8.831 ms | 27 → 5 |
| Scoped overview | 8.030 → 8.566 ms | 8.695 → 12.265 ms | 14 → 12 |
| Architecture graph | 10.261 → 11.748 ms | 11.849 → 20.962 ms | 6 → 6 |
| Source file | 3.254 → 4.498 ms | 4.490 → 5.176 ms | 4 → 4 |
| Filtered logs | 3.890 → 4.929 ms | 5.084 → 5.638 ms | 4 → 4 |
| Incident groups | 8.242 → 9.923 ms | 9.947 → 11.650 ms | 4 → 4 |
| Analysis history | 4.038 → 5.159 ms | 6.084 → 5.721 ms | 7 → 6 |
| Simulation | 45.139 → 47.792 ms | 74.168 → 81.831 ms | 8 → 8 |
| Persisted scan | 81.846 → 89.098 ms | 123.195 → 166.488 ms | 19 → 18 |
| Reprocess 400 incident records | 171.431 → 157.472 ms | 205.459 → 239.547 ms | 128 → 11 |

The repository list now batches bounded snapshot history and latest-job lookups. Snapshot-scoped overview reduces round trips and projects activity fields instead of loading full analysis and job rows. Source reads project the fields needed for authorization and linking. Scan persistence uses bulk inserts and claims jobs with a single update returning the payload. Incident reprocessing fetches per-group event counts and at most 400 samples per group using a window query, then flushes incident rows together. The performance benefit is clearest in statement counts. Several local endpoint medians increased, and the persisted scan and incident reprocessing tails need further measurement.

### Analysis engines

The engine timings exclude HTTP and persistence. Profiling uses an additional untimed sample. Impact traverses the synthetic module chain from its first module. Simulation parses a proposed source edit and compares static graphs. The standalone correlation benchmark calls the public helper separately for each group. The ingestion service reuses one correlation index across its groups.

| Engine workload | Median before → after | p95 before → after |
| --- | ---: | ---: |
| AST scan | 23.818 → 27.877 ms | 28.646 → 30.963 ms |
| Graph metrics | 1.126 → 1.318 ms | 2.321 → 1.792 ms |
| Change impact | 1.613 → 0.779 ms | 1.804 → 1.020 ms |
| Static simulation | 23.262 → 29.270 ms | 32.560 → 69.118 ms |
| JSONL parsing and redaction | 12.676 → 9.099 ms | 13.890 → 14.418 ms |
| Standalone incident correlation | 3.787 → 4.448 ms | 4.428 → 6.495 ms |

AST dumping and child traversal were the leading scan costs in both profiles. Simulation reuses the proposed file's validated AST and still parses the other files for whole-snapshot resolution. Impact reuses each parent's bounded chain prefix and skips duplicate traversal of the same graph. Structural rename matching partitions candidates by their existing body hashes. The log parser avoids parsing structured timestamps twice and reuses compiled redaction expressions.

### Indexes and pooling

| Local SQLite query | Before | After |
| --- | --- | --- |
| Incident group sample | Timestamp index filtered by snapshot, with fingerprint checked afterward | New composite index searches both snapshot and fingerprint in timestamp order |
| Latest repository job | Repository index plus a temporary sort | New covering composite index supplies the latest row directly |

The migration also indexes recent snapshots by repository and creation time. Equal timestamps are ordered by row ID for stable job and incident-sample ordering. The existing PostgreSQL worker pool uses three pooled connections, two overflow connections, pre-ping and an eight-second connect timeout. Pre-ping can add a round trip on reused connections. Local SQLite timing provides insufficient evidence for changing Neon pool settings. Render deployment and live Neon latency, query plans and pool behavior remain unverified. Revision `0002` was applied and checked only on a disposable SQLite database. PostgreSQL DDL was generated offline.

## Verification

| Check | Result |
| --- | --- |
| Backend unit and integration tests | 33 passed |
| Frontend unit tests | 9 passed, including the 7 existing tests |
| Chromium | All 27 existing scenarios passed across four disposable local previews |
| TypeScript, ESLint, production build | Passed. The deferred Monaco size warning and dependency directive warnings remain visible. |
| npm audit and production-only npm audit | Both attempted. Registry DNS returned `ENOTFOUND registry.npmjs.org` and both exited 1 without advisory results. |
| Configuration | `ENABLE_AI=false`. Local evidence assistant, session recovery, repository ownership and revision-specific workflows verified by the existing suites. |

## Reproduce

Run the backend benchmark from `backend`. It sets its own temporary SQLite URL before importing the app.

```powershell
.\.venv\Scripts\python.exe -m scripts.benchmark_performance
```

Build each frontend version, then use `app.preview:app` with `APP_ENV=development`, `ENABLE_AI=false`, `ENABLE_DEMO_MODE=true`, an explicit local SQLite database, and `ALLOWED_ORIGINS` matching the preview URL. Run the browser benchmark from `frontend` against each build.

```powershell
npm.cmd run build
node tests/benchmark-browser.mjs http://127.0.0.1:8797
```

## Modified files

| Area | Files |
| --- | --- |
| Workspace and route boundaries | `frontend/src/` — `main.tsx`, `Workspace.tsx`, `Account.tsx`, `Overview.tsx`, `Repositories.tsx`, `Files.tsx`, `Architecture.tsx`, `Changes.tsx`, `ImpactResult.tsx`, `Simulator.tsx`, `PullRequests.tsx`, `History.tsx`, `Incidents.tsx`, `Logs.tsx`, `LogRow.tsx`, `Intelligence.tsx`. The former `WorkspaceStart.tsx` was split into route and local components. |
| Frontend caching and rendering | `frontend/src/` — `api.ts`, `hooks.ts`, `graph-model.ts`, `GraphView.tsx`, `GraphMiniMap.tsx`, `monaco-core.ts`, `MonacoEditors.tsx`, `MonacoDiff.tsx`, `AnalyticsPanels.tsx`, `ChartCard.tsx`, `ChartPlot.tsx`, `workspace-motion.tsx`, `ui.tsx`, `style.css` |
| Backend and migration | `backend/app/` — `database.py`, `services.py`, `api/analysis.py`, `api/repositories.py`, `engines/impacttrace.py`, `engines/incidentbrain.py`, `engines/repomind.py`, `security/inputs.py`. Migration `backend/alembic/versions/0002_performance_indexes.py`. |
| Benchmarks and tests | `backend/scripts/benchmark_performance.py`, `frontend/tests/benchmark-browser.mjs`, `frontend/tests/api-cache.test.mjs`, `frontend/e2e/analytics.spec.mjs`, `frontend/e2e/dependency-minimap.spec.mjs`, `frontend/e2e/monaco.spec.mjs`, `frontend/e2e/phase6-ui.spec.mjs`, `frontend/e2e/react-flow.spec.mjs` |
| Documentation | `IMPLEMENTATION_STATUS.md`, `docs/limitations.md`, `docs/performance.md` |


## Recovery and revision checkpoint

The locked-out and stale-revision corrections add 192 initial external JavaScript bytes. An isolated build of `0885985` measured 255,940 bytes and the candidate measured 256,132 bytes using the same HTML entry and preload accounting. The entry stays below 350 kB.

One same-origin Windows Chromium 159 sample on disposable SQLite measured 985 ms for landing graph readiness, 1,363 ms for overview, 200 ms for dependencies, 870 ms for source and 1,203 ms for the diff. Initial landing transfers decoded to 589,661 JavaScript bytes with its graph renderer. One minimap zoom trace gave a p95 frame interval of 16.7 ms. The measured JavaScript heap was 19.93 MiB with the diff displayed and 20.65 MiB after the measured route cycles. The sampled workflow made one repository, overview and architecture GET and three source GETs. These single-run timings do not establish a performance trend or hosted latency.
