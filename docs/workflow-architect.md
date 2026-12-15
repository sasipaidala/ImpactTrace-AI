# Intelligent Workflow Architect

Workflow Architect opens from the Workbench navigation or the repository row. The repository and revision controls define the evidence scope. ZIP uploads and GitHub imports build static candidates in the existing analysis job, then persist them inside the immutable snapshot. Cached scans reuse the same snapshot. Legacy snapshots derive workflow summaries on demand and reuse them in a bounded process cache. A workflow-specific failure leaves the canonical architecture available.

## Diagram capabilities

| View | Supported evidence | Limits |
| --- | --- | --- |
| System Architecture | Module graph, directory-aware paths, analyzed languages, cited framework imports and component distribution | Imports suggest framework presence. Deployment boundaries and runtime service topology are unknown. |
| Business Workflow | HTTP routes, matching frontend requests, supported handlers and calls, Python main guards, C/C++ main definitions, Java main candidates and Python branch, return and exception syntax | Steps show bounded graph traversal. Branch semantics, executed order, request success and business rules cannot be established from these observations. |
| API Sequence | Unique supported frontend-to-route matches and linked handlers and calls | No timings, trace IDs, network traffic or service-to-service behavior without static links. |
| Data Flow | Request, handler and supported model-operation relationships already present in the graph | Partial only. General payload, taint, transformation and lineage analysis are unavailable. |
| Database Relationships | SQLAlchemy declarative table and column syntax with literal primary keys and referenced foreign keys | Relationships use unambiguous declared targets. Cardinality, migrations, actual schema state and other ORMs are unavailable. |
| Function Call Graph | Confirmed and inferred RepoMind call and service links. The analytics panel labels the unresolved sample | Dynamically dispatched or unsupported calls may be missing. |
| Dependency Graph and Change Impact | Existing dependency, What-if and impact-engine views reached from the Workbench and component inspector | Depth and risk use documented deterministic analysis, independent of Gemini. |

Existing language adapters cover Python, JavaScript, TypeScript, JSX, TSX, Java, C and C++. Automatic evidence extraction reuses supported parser relationships for each format. The additional source syntax pass only handles Python. Framework import hints include supported imports from FastAPI, Flask, Django, React, Express and Spring. Framework support remains limited to recognized patterns the parser can resolve. The workbench has grid and hierarchy layout, direction, spacing, filters, region fullscreen where supported, a minimap, linked Monaco source references and reduced-motion-aware playback.

## API and privacy

- `GET /api/v1/workflows/{snapshot_id}` reads authorized static findings, graph metrics, revision and optional persisted interpretation. A workflow-specific HTTP 503 can coexist with a working Architecture route.
- `POST /api/v1/workflows/{snapshot_id}` with `{"external":true}` requests or reuses interpretation using the shared Gemini budget. Consent is explicit. Private repositories, ZIPs and demo sessions cannot send evidence.
- `POST /api/v1/repositories/github` accepts optional boolean `interpret_workflows`. A newly queued eligible scan can interpret after the static snapshot commits. A cached import reuses its snapshot. The Workbench action can request interpretation for a previously scanned snapshot.
- Reports use the existing architecture PDF and JSON report pipeline. Exported workflow summaries carry the revision and report generation time. The architecture report uses existing title/source redaction. Standalone SVG and PNG export are unavailable.
- The workflow engine caps candidates at 40, steps at 24 and relationships at 60 per candidate. The canvas displays up to 48 components at once. Strong and weak components use unique directed graph pairs. Fan-in and fan-out count directed neighbors. Degree centrality divides total degree by `n − 1` where available. Reachability counts distinct descendants for summarized nodes. Betweenness uses at most 16 deterministically sampled source nodes and is omitted above 1,500 nodes. Centrality describes graph position.
- Gemini receives at most eight anonymous workflow references, static categories and bounded counts. It receives no repository paths, names, free-text instructions, code or logs from this feature. References must validate against the generated allowlist. Extra structured fields, including invented component, path, line or relationship references, are rejected. Prose stays labeled as a hypothesis. The canonical graph and deterministic risk findings are immutable.
- Revision `0005` adds a snapshot-owned interpretation table with one row per snapshot, configuration invalidation and cascading deletion. Automatic attempts are optional and best effort after the static commit. Cached results use zero Gemini requests. A cache miss makes one bounded generation call with the existing permitted fallback rules. The provider slot and request and token limits were not increased.

## Local acceptance

Run from `D:\workspace\ImpactTrace-candidate-e5a29473\backend` with the verified clean runtime and a new disposable database.

```powershell
$workflowPython = 'D:\ImpactTrace-AI\backend\.venv-clean\Scripts\python.exe'
$workflowDb = (Join-Path ([IO.Path]::GetTempPath()) ('impacttrace-workflow-' + [guid]::NewGuid() + '.db')).Replace('\','/')
$env:APP_ENV = 'development'
$env:DATABASE_URL = 'sqlite:///' + $workflowDb
$env:DIRECT_DATABASE_URL = ''
$env:ENABLE_AI = 'false'
& $workflowPython -m alembic upgrade head
& $workflowPython -m pytest -p no:cacheprovider -q
& $workflowPython -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another terminal run `npm.cmd run dev` from `frontend`. Open the demo, or sign in to a local developer account and upload a supported fixture. Open **Workflow Architect**, switch diagram types and advance the static sequence. Select a source evidence link to open the same snapshot in Monaco. For full bundled Chromium acceptance, build the frontend with `npm.cmd run build` then run `python -m scripts.verify_chromium --workers 2` from `backend`. Use disposable databases. Live Gemini requires separately confirmed Free project eligibility.

## Checked performance

The HTML entry remains 256,132 bytes of JavaScript, matching the previous Windows release measurement. The new route is a lazy-loaded chunk. On a paired local sample of 160 synthetic Python files (640 canonical nodes, 320 edges and 160 candidate entries), median parser and graph build was 30.4 ms before workflow discovery and 51.8 ms with it. The sample is local and does not establish hosted throughput. The 48-node layout microbenchmark averaged 0.004 ms for Grid and 0.023 ms for Hierarchy, excluding renderer work. The stored static findings added no query to the owner/snapshot join. Mock verification covered one accepted generation on a cache miss, no generation on cache reuse, quota fallback and fabricated evidence rejection.

## Verification results

The Windows backend passed 145 tests and the frontend passed 13 unit tests. All 57 Chromium scenarios and the separate restricted-signup smoke passed. Both frontend production builds, Ruff, TypeScript and ESLint passed. Disposable SQLite and PostgreSQL 17.12 over loopback TLS passed fresh migration and upgrades to `0005`. No drift was reported. The PostgreSQL smoke also repeated recovery session revocation and one-winner reset concurrency.

The operator confirmed Free account eligibility, quota and disabled paid billing. A live application route request containing synthetic anonymous workflow evidence returned one validated interpretation using `gemini-3.1-flash-lite`. The repeat POST and subsequent GET reused the persisted result. The request counter stayed at one. The check used a disposable SQLite database and the existing public visibility check. No live Brevo rerun was needed.

The Chromium run captured both palettes. The archived pre-feature Architecture view is in `backups/workflows-before.png`. Current local Playwright captures are `frontend/test-results/workflows-dark.png` and `frontend/test-results/workflows-light.png`.
