# Multi-language and spatial review · 14 December 2026

Local branch `enhancement/polyglot-spatial` builds on `release/submission-20261214` and `checkpoint/unified-verified` at `8c50143104b6ccb4d6f3a14c7d7a80625b246202`. Keep that branch available for rollback. The original release on main is separate. No hosting or live database changes form part of this review.

## Capabilities

| Input | Detection and syntax | Definitions and imports | Edges and impact | Proposed edits | Incident and HTTP evidence |
| --- | --- | --- | --- | --- | --- |
| Python | .py, Python AST | Modules, classes, models, functions, methods, imports, route decorators | Local static links, inferred model and service evidence, reverse traversal | Syntax, signature, imports and structural differences | Python traceback correlation and eligible FastAPI endpoints |
| JavaScript | .js, .cjs, .mjs, TypeScript parser in JS mode | Named functions, arrows, classes, methods, ES imports, limited require and exports | Local module, supported named calls and Express handler links, reverse traversal | Syntax, component and link changes | Literal fetch and Axios requests. No JS stack parser |
| TypeScript | .ts, .cts, .mts, TS syntax | JavaScript subset plus interface and type declarations | As above, including selected literal root aliases | As above, without type checking | Same HTTP support as JS |
| JSX and TSX | .jsx and .tsx, corresponding JSX syntax modes | As above and capitalized functions containing JSX | Selected component calls, named imports and local links | As above | Same HTTP support as JS |
| Java, C, C++, C#, Go, Rust, PHP, SQL, HTML, CSS, Ruby, Vue | Selected extensions counted only | None | None | None | None |
| Root tsconfig.json | Strict JSON up to 32 KiB | Up to 32 single-target prefix paths with root base | Import resolution hints only | Original hints retained | None |

Archive exclusions also cover hidden paths, selected credentials, dependency and build directories, minified JS and declaration files. Other unknown files only increase the excluded count. Source eligibility, analyzed files and issues use separate counts. A repeated symbol counts as a file with an issue. Graph truncation is flagged separately. Existing cached snapshots keep their original findings. Use a new revision or independent ZIP import to inspect previously ignored files.

### How a link is built

1. ZIP and authorized GitHub archives use the same bounds. A single scan accepts up to 300 source files, 256 KiB apiece and 5 MiB in aggregate by default. Python keeps its original identifiers. Script symbols use a language, source path and lexical name chain. Each graph belongs to one immutable snapshot.
2. Python uses its standard AST. A separate Node process calls TypeScript 5.9.3 `createSourceFile` and visits syntax nodes. Project modules are never loaded, built or executed. No type checker, emit, user plugins, downloaded grammars or uploaded packages are involved. The worker uses standard input, a restricted environment, a ten-second execution timeout, a 128 MiB V8 old-space ceiling, one parser slot and per-file depth and visit bounds. The V8 limit does not cap total process memory.
3. Script imports resolve against the in-memory path inventory, including relative paths, unique extension candidates, index files and a narrow set of tsconfig aliases. Re-exports, external packages, runtime dispatch, lexical shadowing and overloaded declarations can be missed. Component detection is a syntactic heuristic. Syntax diagnostics do not guarantee valid types or runtime behavior.
4. A unique method and literal root-relative path can connect a direct fetch or imported Axios request to a recognized Python FastAPI declaration. Literal same-file router prefixes are supported. Dynamic URLs, ambiguous matches, other hosts and unresolved paths stay out of the graph. A match describes a static contract, with both source locations, and cannot prove deployed routing. Complex router mounting, multiple apps, variables, path parameters and proxies require review.
5. NetworkX computes directed module metrics. Reverse breadth-first traversal follows project edges from changes to potential dependents. The simulator compares snapshots in memory and lists up to 50 added and 50 removed link triples. Recorded events and candidate causes remain separate. Local evidence answers link back to available references.

## Visual review

The original landing graph remains interactive. Scroll to Dependency Ripple or choose **See how it works**. Select Orders and play the sequence. Gateway is a direct caller and Storefront is indirect in this illustration. Pause, replay, reset, inspect instant results, rotate and fit. Six scroll captions use ScrollTrigger. The chapter is illustrative and independent of repository scores.

For a real snapshot, open Architecture Intelligence, choose Symbols or API map, then 3D. Use the language and relationship selectors, search, select a component, inspect incoming and outgoing evidence and toggle Neighbors. Switch back to 2D to use the minimap. A page above 40 nodes or 120 visible edges has a textual fallback and a return to 2D. Geometry encodes roles and language accents. Distance carries no risk meaning. Separate layers offsets recognized kinds and leaves others unclassified. Selection and source evidence remain accessible outside the canvas.

Impact analysis can replay actual hop distances without hiding the full results. Incident controls step through timestamped samples at equal intervals. The assistant groups links under the submitted question. Scan markers reflect recorded job progress. Existing dashboard metrics, chart tools and Liquid Optics remain in place.

## Software and assets

| Package | Version | Purpose and license |
| --- | --- | --- |
| TypeScript | 5.9.3 | Backend syntax parser and existing frontend toolchain, Apache-2.0 |
| three | 0.180.0 | Geometry, instancing, lighting and WebGL, MIT |
| @react-three/fiber | 9.8.2 | React 19 scene integration, MIT |
| @react-three/drei | 10.7.9 | OrbitControls, MIT |
| @types/three | 0.187.0 | Development types, MIT. The declarations are newer than the runtime. The exercised API subset was tested in Chromium |
| gsap | 3.15.1 | Timeline, camera, pulses and ScrollTrigger, [standard no-charge license](https://gsap.com/standard-license/). This is a separate license from MIT |

The project generates processor, display, server, utility and storage geometry locally. There are no external models, textures, runtime CDNs, tracking or audio. [Spline plans](https://spline.design/pricing) and a [Sketchfab rack listing](https://sketchfab.com/3d-models/server-rack-62f6779cb7e448b19aaf58544c3c7218) were considered. No third-party assets were imported, so no model attribution or file-size inventory applies. The Tree-sitter bindings and grammars were reviewed but unavailable for local installation. The release uses the [TypeScript parser API](https://github.com/microsoft/TypeScript/wiki/Using-the-Compiler-API) instead. Java and native adapters remain deferred.

## Verification and release gate

See the implementation status for the latest local totals. The browser tests use synthetic credentials and isolated SQLite previews. The production build keeps signup disabled. Real provider calls, live PRs, hosted security, Linux CI and free-tier memory remain unverified on this candidate. The existing GitHub workflow installs the locked parser for both jobs and runs the additional audit on Linux. Require a connected verification run before manual hosting. Python dependencies and Alembic revision 0002 are unchanged.

## Reproduce the local review

Use the existing clean Python environment and installed lockfiles on the reviewed workstation. The preview uses an ephemeral loopback port and temporary SQLite database. It blanks provider credentials and disables remote generation. Press Enter in the terminal to shut it down and discard the test accounts. Do not use private credentials or upload production data.

```powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473'
$mode = 'open'
$env:VITE_REGISTRATION_MODE = $mode
$env:VITE_API_BASE_URL = ''
$env:VITE_GITHUB_URL = ''
$env:ENABLE_AI = 'false'
Push-Location frontend
try {
    npm.cmd run build
    if ($LASTEXITCODE) { throw 'Build failed' }
} finally { Pop-Location }
Set-Location backend
& 'D:\ImpactTrace-AI\backend\.venv-clean\Scripts\python.exe' -c "from scripts.verify_chromium import preview
with preview('$mode') as url:
    print(url, flush=True)
    input('Press Enter to stop. ')"
```

Open the printed URL. For the illustrative system choose **See how it works**. For the upload walkthrough, visit `/register` with a synthetic identity, choose Connect a repository, ZIP upload, select the accompanying `order-suite.zip` and start analysis. Open the latest snapshot. Expect five supported files analyzed and Go skipped. Choose Architecture Intelligence, Symbols, TypeScript and search for `load`. Check the HTTP evidence for GET /orders, clear search and language, then select API map. Compare 3D and 2D, toggle Neighbors, follow the source link and check Monaco. Repeat in light mode. For a restricted review change `$mode` to `'disabled'` and rerun the entire block. Keep the hosted build and API restricted. The local open build exists only for isolated ZIP review.

## Local results

The 135 existing checks and 11 additional checks passed. The final application code is at `735ae8ac063abf5a801eba62f23026489322bb5b`. The review commit adds documentation and captures.

| Check | Result |
| --- | --- |
| pytest | 86 passed, one Starlette test client deprecation warning |
| Frontend unit suite | 12 passed |
| Chromium | 47 passed, including mixed ZIP, HTTP evidence, source and 2D/3D selection, ripple controls, reduced motion and fallback |
| Disabled signup smoke | 1 passed against the restricted production build |
| Other checks | TypeScript, ESLint, open and restricted production builds, pip check and isolated SQLite migration through 0002 passed |
| Install | Windows Python 3.13.2 and Node 26.14.0. Locked backend and frontend npm trees installed offline from cache. Python requirements unchanged |
| Security | Credential scanner checked 185 Git index entries and 54 build files against token patterns and configured secret values, with zero findings. No CSP relaxation or external model fetches. Local AI generation disabled |
| Pending | Ruff 0.15.12 unavailable locally. npm full, production and parser audits blocked at registry lookup. Python advisory service unreachable. No new Linux, hosted or CI result |

Before hosting, verify both locked npm trees and the hashed Python lock with connected Linux CI. Check that Node runs alongside Python on the chosen Render service. Verify free-tier process memory and proxy configuration. Check the target database revision first. A database already at 0002 needs no new migration for these changes. There was no write to Neon. No live PR, provider or user acceptance result is implied.

### Performance

Chromium 159.0.8154.6 on Windows, 1440 × 1000, loopback production builds, temporary SQLite. One comparison run on an archive of the previous checkpoint and two new runs. These small samples include Playwright waits and are not hosted latency measurements.

| Measurement | Previous checkpoint rerun | Candidate |
| --- | ---: | ---: |
| Initial JS, bytes including bootstrap | 255,552 | 255,706 |
| Landing JS, decoded bytes before scrolling | 587,378 | 589,042 |
| Landing ready, ms | 1,185 | 1,176–1,186 |
| Dashboard ready, ms | 1,873 | 1,871–1,892 |
| Dependencies ready, ms | 179 | 263–269 |
| Minimap frame p95, ms | 16.7 | 16.8 |
| Source ready, ms | 876 | 944–1,476 |
| Diff ready, ms | 1,190 | 1,207–1,219 |
| Post-diff JS heap, MiB | 20.55 | 20.66–20.67 |

The graph and source waits increased. Profile both on target hardware. The shell remains below 350 kB. The separate renderer adds 896,182 bytes (239.90 kB gzip). Other deferred chunks include GSAP at 69,972 bytes, Ripple at 46,542 bytes and Spatial at 4,120 bytes. The landing gate waits for scroll or explicit interaction. An open-signup local run recorded 591,618 browser-reported JS transfer bytes including header estimates. Compression and network costs can differ on a host.

A separate software WebGL probe at 1440 × 740 measured 980 ms from scroll to scene readiness and 16.7 ms p95 for 40 animation-frame intervals during rotation. Switching a 20-node, 20-link demo into 3D took 376, 447 and 485 ms. Garbage-collected JS heap samples were 15.45, 15.61 and 15.75 MiB. Short samples cannot rule out leaks or measure GPU memory. The landing scene fit both themes at 390, 768, 1024, 1440 and 1920 px. Keyboard, reduced motion, unmount and no-WebGL paths were exercised. Formal contrast, screen reader and physical mobile testing remain open.

An additional synthetic chain of 125 TypeScript files produced 250 matching components. Upload click to UI completion took 2,438 ms. Architecture navigation to the 2D minimap took 523 ms. The first 32-node, 30-link spatial page took 893 ms and the sampled frame interval p95 was 33.3 ms. Expanding beyond the limit showed the fallback with zero mounted canvases. The measurements describe browser frame callbacks under SwiftShader and do not establish sustained rendering rates.

### Remaining scope

The six scroll captions do not drive a full camera journey. Evidence is grouped by question, change deltas are lists and incident playback steps through timestamped samples. Advanced animated constellations, full diff morphing, further language adapters and third-party scene assets are deferred. The 2D graph stays the primary evidence view. Hosted release and user acceptance remain pending.

## Files changed from the recovery checkpoint

```text
.github/workflows/verify.yml
.gitignore
IMPLEMENTATION_STATUS.md
README.md
backend/app/api/analysis.py
backend/app/api/intelligence.py
backend/app/api/repositories.py
backend/app/engines/impacttrace.py
backend/app/engines/polyglot.py
backend/app/engines/repomind.py
backend/app/engines/scripts.cjs
backend/app/languages.py
backend/app/security/inputs.py
backend/app/services.py
backend/package-lock.json
backend/package.json
backend/tests/test_polyglot.py
docs/deployment.md
docs/limitations.md
docs/performance.md
docs/release-verification.md
docs/screenshots/spatial/flat.png
docs/screenshots/spatial/graph-light.png
docs/screenshots/spatial/ripple.png
docs/spatial-review.md
frontend/e2e/optics.spec.mjs
frontend/e2e/phase6-ui.spec.mjs
frontend/e2e/spatial.spec.mjs
frontend/e2e/themes.spec.mjs
frontend/e2e/unified.spec.mjs
frontend/package-lock.json
frontend/package.json
frontend/src/Account.tsx
frontend/src/Architecture.tsx
frontend/src/Changes.tsx
frontend/src/Files.tsx
frontend/src/ImpactResult.tsx
frontend/src/Incidents.tsx
frontend/src/Intelligence.tsx
frontend/src/Landing.tsx
frontend/src/MonacoDiff.tsx
frontend/src/MonacoEditors.tsx
frontend/src/Overview.tsx
frontend/src/Playback.tsx
frontend/src/PullRequests.tsx
frontend/src/Renderer.tsx
frontend/src/Repositories.tsx
frontend/src/Ripple.tsx
frontend/src/Simulator.tsx
frontend/src/Spatial.tsx
frontend/src/Workspace.tsx
frontend/src/monaco-core.ts
frontend/src/optics.ts
frontend/src/spatial.css
frontend/src/style.css
frontend/src/types.ts
render.yaml
```
