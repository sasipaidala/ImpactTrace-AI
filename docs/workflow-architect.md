# Intelligent Workflow Architect

## Graph and semantic refinement

The Workflow Architect uses its own responsive React Flow presentation. Variable-width typed cards expose icons, certainty-styled and directional edges, labels on focused relationships, and static condition diamonds. System Architecture groups the module view by presentation role. Its inspector can expand an individual module into canonical components. The graph filters and cited evidence are collapsible. Desktop users can resize the inspector with the width control. The minimap opens on demand, and fitting follows topology changes and canvas resizes. Playback provides step descriptions, speed, reset, and a path highlight. Reduced motion retains manual navigation.

A decision diamond cites recognized source syntax and its owning candidate. The graph does not assign true or false outcomes to relationships. Data lineage, database cardinality and full external-service or deployment topology remain limited to available evidence. Unresolved references are cited in a separate inspector section. Dependency and Change Impact retain their dedicated views. Reports remain the supported export path. Standalone SVG and PNG export were deferred because a durable redaction and snapshot-provenance contract for detached images was not verified.

Gemini now receives anonymous, bounded step records with fixed roles, HTTP operation categories, and typed links. A limited Python evidence pass recognizes explicitly imported framework dependencies, security declarations, validators, HTTP clients and SQL statement constructors. The provider input includes only allowlisted categories and anonymous ordinals. It excludes source strings, names, literal URLs, paths, and conditions themselves. Step descriptions must reference a valid step in the asserted workflow. Valid descriptions attach to the canonical component on the server, and never change graph evidence or metrics. The existing public visibility and consent checks remain mandatory. Saved older interpretations become cache misses under the revised configuration. This visual refinement originally shipped with schema `0005`.

A local paired 48-node computation measured 0.057 ms for the previous hierarchy function, 0.076 ms for the workflow placement and 0.087 ms for system grouping. These are layout calculations only, excluding network and browser painting. The local implementation keeps the tested cards separated without another dependency. ELK.js was not installed or benchmarked.

### Refinement verification

Windows regression passed 146 backend tests, 14 frontend unit tests, 57 Chromium scenarios and one restricted-signup smoke. Ruff, TypeScript, ESLint and both production build modes passed. The initial JavaScript measured 256,204 bytes, up 72 bytes from the baseline. A synthetic live request returned three validated step explanations using `gemini-3.1-flash-lite`. The repeat used the saved result without another generation request.

| Public repository | Canonical nodes / relationships | Candidates | Import through analysis | Browser navigation through rendered System graph |
| --- | ---: | ---: | ---: | ---: |
| [FastAPI CRUD](https://github.com/testdrivenio/fastapi-crud-async) | 54 / 7 | 6 | 1,567 ms | 1,018 ms |
| [FastAPI and React](https://github.com/jarrettmeyer/fastapi-react) | 41 / 23 | 8 | 3,465 ms | 996 ms |
| [Spring REST Service](https://github.com/spring-guides/gs-rest-service) | 22 / 2 | 2 | 3,250 ms | 945 ms |
| [finsberg/fastapi-react-app](https://github.com/finsberg/fastapi-react-app) | 183 / 103 | 12 | 7,149 ms | 1,262 ms |
| [marcslopz/monorepo](https://github.com/marcslopz/monorepo) | 1,168 / 734 | 28 | 6,089 ms | 1,084 ms |

These are initial individual local samples including GitHub transport, API readiness polling and browser component initialization. They do not establish hosted latency or a before-and-after paint comparison. The public acceptance checks used disposable SQLite and left Gemini off. The official FastAPI full-stack template hit the archive safety boundary. The other two mixed-language imports exercised the larger-node path with the boundary intact. A final re-import of the 1,168-node repository verified 16 visible cards, a distinct next page and a 119 px rendered first-card width on the second page at 1,500 px viewport width.

Local captures are under `frontend/test-results/workflow-refinement`. These include public System Architecture, Business Workflow and API Sequence views and controlled Database Relationships, analytics, fullscreen and Platinum Mocha mobile views. The live AI check used anonymous evidence from a synthetic fixture.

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
- `POST /api/v1/workflows/{snapshot_id}` with `{"external":true}` requests or reuses interpretation using the shared Gemini budget. Phase 13.3 requires a current account grant and explicit request consent. Private repositories, ZIPs and demo sessions cannot send evidence.
- `POST /api/v1/repositories/github` accepts optional boolean `interpret_workflows`. A newly queued eligible scan can interpret after the static snapshot commits. A cached import reuses its snapshot. The Workbench action can request interpretation for a previously scanned snapshot.
- Reports use the existing architecture PDF and JSON report pipeline. Exported workflow summaries carry the revision and report generation time. The architecture report uses existing title/source redaction. Standalone SVG and PNG export are unavailable.
- The workflow engine caps candidates at 40, steps at 24 and relationships at 60 per candidate. System Architecture shows up to 16 cards per page to keep larger imports readable. The other views display up to 48 components at once. Strong and weak components use unique directed graph pairs. Fan-in and fan-out count directed neighbors. Degree centrality divides total degree by `n − 1` where available. Reachability counts distinct descendants for summarized nodes. Betweenness uses at most 16 deterministically sampled source nodes and is omitted above 1,500 nodes. Centrality describes graph position.
- Gemini receives at most six anonymous workflow references with bounded step and relationship records. It receives no repository paths, names, free-text instructions, code or logs from this feature. References must validate against the generated allowlist. Extra structured fields, including invented component, path, line or relationship references, are rejected. Prose stays labeled as a hypothesis. The canonical graph and deterministic risk findings are immutable.
- Revision `0005` adds a snapshot-owned interpretation table with one row per snapshot, configuration invalidation and cascading deletion. In Phase 13.3 imports remain static. A developer with current eligibility can request interpretation from the Workbench. Cache reads still require eligibility. A cache hit sends no Gemini request. [Gemini consent, quotas and release gates](gemini-runtime.md)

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
