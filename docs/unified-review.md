# Architecture Intelligence and Liquid Optics sidebar

14 December 2026 · Phase 10B.2A.2 · Local review pending

The branch `ui/unified-architecture` starts at the clean Neon Obsidian checkpoint `295b009c5541354c9d008165e4039de869d2918a`, tagged locally as `checkpoint/10b-2a-1`. The protected private main remains at `adedd2172ec42b1ab640aac517c6c4fe96af8fd5`. No push, merge, migration, provider activation or hosting change was made.

## Run locally

Start from a private browser window. Keep the PowerShell terminal open.

~~~powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\backend'
& 'D:\ImpactTrace-AI\backend\.venv-clean\Scripts\python.exe' -c "from scripts.verify_chromium import preview
with preview('disabled') as url:
    print(url, flush=True)
    input('Press Enter to stop the preview. ')"
~~~

Visit the printed loopback address. This helper waits for readiness, serves the restricted production frontend and API together and uses a disposable SQLite database. Registration and Gemini are disabled. Enter in PowerShell stops the server. Use the demo for this review. The optional developer fixture in [the previous review](optics-review.md#optional-developer-session) can exercise local ZIP imports. If a rebuild is needed, use the existing dependencies from the checkout in a separate terminal.

~~~powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\frontend'
if ((git branch --show-current) -ne 'ui/unified-architecture') { throw 'Check the review branch.' }
$env:VITE_REGISTRATION_MODE = 'disabled'
$env:VITE_API_BASE_URL = ''
$env:VITE_GITHUB_URL = ''
npm.cmd run build
~~~

## Manual acceptance

1. Choose **Explore live demo**. Open Architecture Intelligence under Understand. Confirm a single navigation entry, breadcrumb and heading. Open the former path `/app/dependencies?node=store.services.checkout` on the same origin. Expect Symbols, Grid, selected checkout and the canonical architecture URL. Use Back and Forward.
2. Try Modules, Symbols and API map in both Grid and Hierarchy. Compare main and miniature nodes and links. Drag, zoom, fit, enlarge and collapse the minimap. Reset positions. Expand the graph and try search and filters.
3. In Symbols inspect checkout's incoming and outgoing evidence and its indirect paths. In API map inspect an inferred handler. Open the source line, return, and check the revision, filters and zoom. Try Analyze impact, Simulate edit and Ask assistant.
4. Open Export report. Generate the architecture and dependency reports separately and download both PDFs. Each covers its snapshot, independent of the graph filters.
5. Try the sidebar using keys and touch. Switch between adjacent pages, then between groups. Collapse it and open a short mobile drawer, scroll and dismiss with Escape. Repeat in both themes and with reduced motion. Search for “dependency explorer” in the command palette.
6. A demo or developer should see no Administration entry. A local administrator can inspect the latest 100 audit event names and times. No account editing is exposed.

## Implementation and limits

The former pages used a single graph implementation with different starting modes, labels and report links. The unified route is `/app/architecture`. Legacy navigation replaces the current history entry while preserving the supplied parameters and fragment. Unknown or inaccessible snapshot pins show an unavailable state. Explicit revision links remain pinned when opening component actions.

The API view includes endpoints and their direct neighbors. Only recorded endpoint relationships render there. The evidence panel links to the actual file and line with resolution labels. Modules group links by module pair and type and show one example. Symbols and API map offer up to 20 example two-step outgoing paths when supported. Static results cannot establish all runtime behavior. Graph pages stay bounded to 32 or 100 components. Hierarchy now works through that expanded limit.

A bounded in-memory map stores recent graph preferences and the last compatible camera per view in the authenticated workspace. Browser history receives an opaque identifier. Explicit query parameters are restored on direct loads. Unsaved filters, camera and manually dragged positions are not guaranteed after reload, a new layout or session change. Existing owner-scoped reads serve graph and source data.

The sidebar has one decorative spring lens. It follows the link within its scroll container, stretches according to velocity, refracts at the destination across group headings and settles without a permanent render loop. Active links retain native semantics. Resizing, hidden documents, offscreen suspension, reduced motion and unmount are handled. Closing the drawer on the navigation event avoids closing a freshly reopened drawer when a deferred page finishes loading.

The existing ZIP, log and patch controls, progress, PDF and CSV handoff, confirmations, notifications, search and theme controls were reviewed. The scan completion test exposed a race in the repository summary. Reading jobs before snapshots prevents a completed scan from stopping client polling on a stale snapshot list. The query count, ownership predicates, immutable revisions and API schema are unchanged.

The supplied glass references were reviewed as text. The original project spring and independent CSS surfaces are reused. No unlicensed reference code, dependencies, sound, external scripts or third-party models were added. No multi-language or cinematic work was started.

## Verification

- 78 backend tests including a deterministic interleaved scan test, 12 frontend unit tests, 44 Chromium scenarios including five new ones, and one registration-disabled smoke test passed. Total 135. Existing test-client deprecation warning remains.
- Frontend TypeScript, ESLint, fixture and restricted production builds, and Python pip check passed. The full browser suite used isolated SQLite instances and a brief shutdown grace period. Tests for the former navigation now select the appropriate modes in the unified view. The offscreen test asserts that its lens leaves the viewport before checking for suspension.
- Both palettes and five widths (390, 768, 1024, 1440 and 1920 CSS pixels) were exercised. Tests cover keyboard focus, drawer touch, reduced motion, saved theme, sessions, graph viewport, Monaco edits, report generation and downloads. Additional local checks covered rapid drawer navigation, camera restoration and an actual temporary administrator reading the API. No physical-device, screen-reader, cross-browser or hosted verification is implied.
- The publication scanner checked the Git index and restricted build. The 15 review PNGs and WebM also passed byte-signature and applicable metadata checks. The captures used synthetic demo data. Automated scans cannot identify every secret in pixels.
- Fresh npm full and production audits could not resolve the npm registry. Isolated Python pip-audit could not resolve PyPI. Pinned Ruff was unavailable locally. Run them in a connected environment before release. Protected main's CI does not cover this branch.

## Performance

Same local production build settings, Chromium 159, Windows and disposable SQLite. Browser results are medians of three launches per build. Timing starts with the navigation action. The previous dependency sidebar entry was replaced by the dashboard Dependencies metric for the equivalent Symbols and Grid destination.

| Measurement | Previous optics | Unified |
| --- | ---: | ---: |
| Initial JavaScript including runtime and initializer, bytes | 255,137 | 255,552 |
| Landing JavaScript, decoded bytes | 586,926 | 587,375 |
| Landing graph detected, ms | 950 | 971 |
| Overview through first chart, ms | 863 | 840 |
| Symbols and Grid ready, ms | 122 | 149 |
| Code explorer ready, ms | 861 | 867 |
| Sample diff ready, ms | 1,171 | 1,182 |
| Minimap frame p95, ms | 16.8 | 16.7 |
| Heap after editor cycles, MiB | 20.36 | 20.57 |

The first overview launch took 1,396 ms before and 1,362 ms after. The other two times were below 870 ms on both builds. The script observed one architecture read per run. The sidebar sample switched eight times between preloaded Settings and Help and Support. Over 184 active frame intervals the median and p95 were both 16.7 ms. The transitions settled in about 400 ms. These local samples do not establish a guaranteed frame rate or long-term memory stability.

## File inventory

- New components and state helpers in `frontend/src` are `NavigationLens.tsx` and `architecture-view.ts`.
- Modified in `frontend/src` are `Account.tsx`, `Architecture.tsx`, `Files.tsx`, `GraphView.tsx`, `Intelligence.tsx`, `LiquidTabs.tsx`, `Overview.tsx`, `Workspace.tsx`, `graph-model.ts`, `hooks.ts`, `optics.css`, `optics.ts`, `style.css`, `tokens.css` and `ui.tsx`.
- New `frontend/e2e/unified.spec.mjs` and updated scenarios in the same folder for analytics, demo, dependency-minimap, minimap-replica, monaco, optics, phase4-graph, phase4-motion, phase6-ui, react-flow and themes. Updated `frontend/tests/benchmark-browser.mjs`.
- Backend changes in `backend/app/services.py` and `backend/tests/test_api.py`.
- Notes in `IMPLEMENTATION_STATUS.md`, `docs/user-guide.md` and this review. The local recording and screenshots are excluded from Git.

Stop the preview before switching branches. For rollback with a clean checkout, switch back to `ui/neon-obsidian-optics` and rebuild its restricted frontend using the prior review guide. No schema changes are needed.
