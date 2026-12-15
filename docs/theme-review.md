# Living Architecture theme review

Phase 10B.2A · 13 December 2026 · Local review pending

The private release is `adedd2172ec42b1ab640aac517c6c4fe96af8fd5`. Only that release has [verified GitHub Actions results](https://github.com/sasipaidala/ImpactTrace-AI/actions/runs/48796573735). The changes below are on `ui/living-architecture-2a`. No remote branch, database or hosting configuration changed.

## Run the isolated review

The restricted build is already in the review checkout. Stop any previous preview first. Use a fresh private browser window to avoid sharing localhost cookies with other sessions. Paste this into Windows PowerShell.

~~~powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\backend'
& 'D:\ImpactTrace-AI\backend\.venv-clean\Scripts\python.exe' -c "from scripts.verify_chromium import preview
with preview('disabled') as url:
    print(url, flush=True)
    input('Press Enter to stop the preview. ')"
~~~

Open the printed loopback URL. The existing preview helper binds a free port, waits for readiness and serves the frontend and API together. It uses a disposable SQLite file, disables signup and Gemini, clears provider overrides for its subprocess and enables the synthetic demo. Press Enter in PowerShell to stop and discard this session. These commands were checked interactively. The preview served the page, theme script, health and readiness endpoints with HTTP 200.

If the built files are missing or the branch has changed, check the branch first. Rebuild in a separate PowerShell window with the existing locked dependencies.

~~~powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\frontend'
git status -sb
$env:VITE_REGISTRATION_MODE = 'disabled'
$env:VITE_API_BASE_URL = ''
$env:VITE_GITHUB_URL = ''
npm.cmd run build
~~~

The approved version remains recoverable from local `main`. Stop the preview and check for local edits before switching branches. Rebuild after switching because Git does not restore generated assets. The original development folder and private configuration remain separate.

## What to inspect

1. Use the sun or moon in the public navigation and the sign-in header. Reload with a saved preference. Check the first background, focus outline and logo. In this build, visiting `/register` should show sign-in.
2. Choose **Explore live demo**. Compare the overview, repository scope, chart labels, legend and empty states. Data comes from the synthetic checkout fixture.
3. Select a node and zoom in Architecture and Dependencies. Switch palettes without leaving either graph. Check component identity, arrow direction, inferred dashes, selection and both minimaps.
4. Read a file in Code explorer. In What-if simulator choose **Try sample fix**, change palettes, then try Undo. The edit, source revision and cursor context should remain usable.
5. Check severity tags, reports and Local evidence. Use **Settings → Theme** to choose Dark · Obsidian Forest, Light · Platinum Mocha or the system setting. Save preferences and refresh. Device changes should affect only system mode.
6. Check keyboard navigation, reduced motion, zoom and narrow windows. Record the page, theme, viewport and expected and observed behavior. Manual acceptance is outstanding.

The local comparison viewer is generated in `frontend/test-results/theme-review.html`. It contains 24 real captures for six screens in two themes before and after the change. Use the theme buttons, screen selector and slider. Independent sessions have different timestamps. The viewer is excluded from publication.

## Implementation inventory

All paths below are relative to the repository root.

| Area | Files |
| --- | --- |
| Theme tokens and utility mapping | `frontend/src/tokens.css`, `frontend/src/style.css`, `frontend/tailwind.config.js` |
| Initial paint and brand | `frontend/index.html`, `frontend/public/assets/theme-init.js`, `frontend/public/mark.svg` |
| Theme controls, settings and transitions | `frontend/src/main.tsx`, `frontend/src/ui.tsx`, `frontend/src/Workspace.tsx`, `frontend/src/Account.tsx`, `frontend/src/Landing.tsx` |
| Graphs, minimaps and chart series | `frontend/src/graph-appearance.tsx`, `frontend/src/GraphView.tsx`, `frontend/src/GraphMiniMap.tsx`, `frontend/src/analytics.ts`, `frontend/src/AnalyticsPanels.tsx` |
| Monaco syntax, selection and diff | `frontend/src/monaco-core.ts` |
| Browser regression | `frontend/e2e/phase6-ui.spec.mjs`, `frontend/e2e/themes.spec.mjs` |
| Review notes | `IMPLEMENTATION_STATUS.md`, `docs/theme-review.md` |

Existing settings values and API payloads are unchanged. CSS variables update memoized graphs, minimaps and Recharts without layout recalculation in the graph model. Monaco registers the resolved hex colors when each palette is needed. Explicit toggles use a short native view transition where available. Reduced motion and unsupported browsers switch directly. The same-origin startup script works under the existing CSP. Future material and lighting tokens are defined. No WebGL code, model download or new dependency was added.

## Local verification

| Check | Result |
| --- | --- |
| Backend | 77 passed on the clean interpreter. One existing Starlette deprecation warning. pip check passed. |
| Frontend | 12 unit tests passed. TypeScript, ESLint, open and restricted production builds passed. Existing Vite dependency directive and large deferred chunk warnings remain. |
| Chromium 159.0.8154.6 | 29 existing scenarios and four new theme scenarios passed. Restricted signup, demo, deep link and retry smoke also passed. Total across backend, units and browser checks is 123. |
| Layout | Three public screens and all 15 workspace pages checked in both themes at 390, 768, 1024, 1440 and 1920 CSS pixels. The full suite uses isolated open-registration fixtures. The final build and smoke use closed registration. |
| Accessibility | 50 token pairs per palette. Lowest tested text ratios were 5.04 to 1 dark and 5.05 to 1 light. Lowest tested non-text ratios were 4.01 and 4.04 to 1. Focus, keyboard toggling, reduced motion, persistence, session restoration, selection, viewport, draft and undo checks passed. This is a targeted Chromium assessment. Assistive technology, physical touch devices and other browsers still need review. |
| Security | Backend, CSP, dependency manifests and locks unchanged. Zero redacted scan findings across 157 index entries and 43 restricted build files. The separate 24 PNG captures also passed the signature and metadata check. |
| Outstanding tooling | Neither npm audit could resolve the npm registry. Isolated pip-audit 2.10.1 could not resolve PyPI for the exact clean Windows freeze. Ruff 0.15.12 was absent and could not be downloaded. Rerun those checks with network access before publishing. Earlier main results are historical. |

## Performance

Same Windows checkout, production registration-disabled builds, 1440 × 1000 headless Chromium and the existing browser benchmark. Times and renderer heap are medians of three fresh contexts per build. Initial script totals include all synchronous and preloaded JavaScript, including the new 320-byte initializer. The landing transfer includes the interactive React Flow graph.

| Metric | Approved release | Local branch |
| --- | ---: | ---: |
| Initial JavaScript, bytes | 250,817 | 252,610 |
| Landing JavaScript, decoded bytes | 578,635 | 580,608 |
| Landing graph ready, ms | 524 | 586 |
| Demo entry through first chart, ms | 895 | 1,378 |
| Dependencies ready, ms | 163 | 134 |
| Code ready, ms | 987 | 1,071 |
| Simulator with sample diff, ms | 1,186 | 1,174 |
| Minimap zoom frame p95, ms | 16.7 | 16.8 |
| Renderer heap after diff cycles, MiB | 20.28 | 20.29 |

One demo-entry measurement took 7,024 ms. Five follow-up timings with chart color checks were 1,550, 959, 983, 957 and 936 ms. The median was 959 ms. The outlier did not recur and its cause is undetermined. The benchmark recorded the same API read counts in both builds. These short local samples do not establish hosted speed or long-term memory stability.

Phase 10B.2B, 3D-specific tests, publication and deployment require later decisions. No manual approval has been assumed.


## Recovery and revision visual review

The authentication flow reuses the existing neutral sign-in panel and six-tile input. The cyan focus ring follows the actual native input. The light mobile invalid state pairs an explicit error and disabled resend countdown with the red outline. Server acceptance drives the verified capsule, and successful reset drives the distinct completion heading. Both palettes and reduced motion were exercised in Chromium.

The workspace keeps the repository and revision selectors beside command search. Architecture uses the graph alongside named evidence, source references and next actions. Impact and simulation preserve that revision when moving into architecture, and an unavailable snapshot leaves the selector empty until the user chooses. Incident, health and reporting captures expose their actual evidence and status. The before-and-after login captures, representative current workspace captures and compact screenshots are local test artifacts under `frontend/test-results/visual-review`. Recovery and expanded graph captures are in `frontend/test-results`. Review represents sampled Chromium views and does not establish cross-browser or accessibility certification.
