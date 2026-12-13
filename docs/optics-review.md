# Neon Obsidian and Liquid Optics

Phase 10B.2A.1 · Local review pending · 13 December 2026

The local branch `ui/neon-obsidian-optics` starts from the clean theme commit `11ca7949d46963c4b001c5e307e9932ee5bb3e7b`, tagged locally as `checkpoint/10b-2a`. The published private main remains at `adedd2172ec42b1ab640aac517c6c4fe96af8fd5`. No changes to hosting, databases, provider settings or the original development checkout were needed. The prior [theme review](theme-review.md) describes the parent build.

## Run the review

Use the registration-disabled build in this checkout. Open a new private browser window to isolate localhost cookies. In PowerShell run

~~~powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\backend'
& 'D:\ImpactTrace-AI\backend\.venv-clean\Scripts\python.exe' -c "from scripts.verify_chromium import preview
with preview('disabled') as url:
    print(url, flush=True)
    input('Press Enter to stop the preview. ')"
~~~

Open the printed loopback URL. A single server provides the app and API on an available port with disposable SQLite, demo mode, disabled signup and AI off. Enter in PowerShell stops the server and releases the database. No Vite proxy is needed. If the build is missing, first run the following in a separate terminal with the existing dependencies.

~~~powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\frontend'
if ((git branch --show-current) -ne 'ui/neon-obsidian-optics') { throw 'Check the branch before building.' }
$env:VITE_REGISTRATION_MODE = 'disabled'
$env:VITE_API_BASE_URL = ''
$env:VITE_GITHUB_URL = ''
npm.cmd run build
~~~

1. On the landing demo, switch Architecture, Change impact and Incident. Use arrow keys, Home and End. The pressed button, graph and evidence should agree. Repeat with reduced motion enabled.
2. Choose **Explore live demo**. In Settings, try Light, Dark and System. Save, refresh and check the selected repository. In Dependencies change the scope and layout. Both minimaps should retain their selection across theme changes. Check an unsaved edit in the simulator.
3. In Log explorer drop or select a synthetic UTF-8 log. Try replacing and removing it. An example line is `2026-12-10T08:42:00Z ERROR sample checkout failed`. Upload and inspect the result, then export filtered CSV. Small local transfers may complete before a visible animation frame. Browser network throttling makes intermediate states easier to inspect.
4. In Reports generate a demo report, request the PDF and check the browser's downloads. Cancel deletion, try Escape and verify the report remains. Only confirm on a disposable report. The success receipt follows the server response.
5. Imports are developer-only. For ZIP and repository deletion review use the optional developer session below. Do not submit third-party code or credentials for this review.

### Optional developer session

Stop the first preview. In a fresh PowerShell window the following starts a local developer fixture with disabled registration. The random password stays in that terminal. Use the generated ZIP on the Repositories page. Stop with Ctrl+C. The printed temporary folder contains only this session's SQLite data and synthetic ZIP and may be discarded after shutdown.

~~~powershell
$repo = 'D:\workspace\ImpactTrace-candidate-e5a29473'
$python = 'D:\ImpactTrace-AI\backend\.venv-clean\Scripts\python.exe'
Set-Location "$repo\backend"
$uatDir = Join-Path $env:TEMP ('impacttrace-optics-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $uatDir | Out-Null
$env:DATABASE_URL = 'sqlite:///' + (Join-Path $uatDir 'uat.db').Replace('\','/')
$env:APP_ENV = 'development'
$env:ENABLE_AI = 'false'
$env:ENABLE_DEMO_MODE = 'true'
$env:REGISTRATION_MODE = 'disabled'
$env:ALLOWED_ORIGINS = 'http://127.0.0.1:8000'
foreach ($name in 'DIRECT_DATABASE_URL','JWT_SECRET_KEY','PAGES_PROXY_SECRET','GEMINI_API_KEY','GITHUB_TOKEN') {
    [Environment]::SetEnvironmentVariable($name, '', 'Process')
}
Compress-Archive -Path "$repo\backend\app\demo\project\*" -DestinationPath (Join-Path $uatDir 'checkout-sample.zip')
@'
import secrets
from app import config
from app.database import Base, DB, User, engine
from app.security.auth import hash_password
assert engine.dialect.name == 'sqlite' and not config.AI
Base.metadata.create_all(engine)
password = secrets.token_urlsafe(18)
with DB.begin() as session:
    session.add(User(name='Review', email='developer@example.test', role='developer', password=hash_password(password)))
print('developer@example.test', password)
'@ | & $python -
if ($LASTEXITCODE -ne 0) { throw 'Review account setup failed.' }
Write-Host $uatDir
& $python -m uvicorn app.preview:app --host 127.0.0.1 --port 8000 --no-proxy-headers
~~~

Open [the local developer preview](http://127.0.0.1:8000) and sign in. Use a free port 8000 for this optional session.

## What changed

- Neon Obsidian uses black, charcoal and platinum. Cyan marks transfer activity, green marks success and crimson signals risk. Platinum Mocha keeps its ceramic and lavender surfaces. Optical effects are limited to selected controls.
- The lens uses a bounded spring and an SVG contour with two cubic shoulders. It stretches and compresses with speed. Animation updates the element directly and stops on settling, hiding, scrolling offscreen or unmounting. A reduced-motion preference or at most two logical processors selects the immediate lens. Native buttons with pressed states represent mutually exclusive options. Existing select menus remain available for theme and layout. There is no new audio or 3D runtime.
- Form uploads use native multipart progress through the same authorization, timeout, renewal and session checks. Transfer completion is separate from server processing. Repository progress comes from the actual job. A patch is read locally for static analysis. PDF and CSV exports use byte progress only with an unencoded body and known size. Otherwise the ring is indeterminate. Success reports browser handoff, never a verified disk write. The receipt timeout only clears feedback.
- Repository and report deletion retain a modal dialog with consequences, initial Cancel focus, Escape, explicit destructive action and a pending guard. On success the actions resolve to a single receipt. The separation and return use a CSS bridge and scale animation inside the dialog. They do not move the originating list button across the page.
- The seven supplied reference files were inspected as text, including the embedded engines in the HTML. No license was present. No demonstration script was executed or copied into the app. The controls independently approximate the glass with gradients, SVG, springs and CSS instead of a per-frame sampled contour grid. No dependencies, remote scripts or new services were added.

## Local verification

| Check | Result |
| --- | --- |
| Backend | 77 pytest passes, one existing Starlette test-client deprecation warning. Clean interpreter pip check passed. |
| Frontend | 12 unit passes, ESLint and TypeScript passed. Production builds with open fixtures and with disabled registration passed. Deferred bundle and dependency directive warnings remain. |
| Chromium 159 | All 33 previous and 6 new scenarios passed. Windows held a temporary SQLite file during combined runner cleanup after 24 reported passes. The other 15 passed in a separate invocation with fresh databases and extra shutdown time. One additional restricted-release smoke passed. Total 129. |
| Accessibility | Three public and 15 workspace screens in both palettes at 390, 768, 1024, 1440 and 1920 CSS pixels. Long filenames and confirmation controls also checked with emulated touch. Semantic token contrast checks, keyboard operation, focus, reduced motion, viewport, unsaved Monaco edits and refreshed sessions passed. No physical-device, assistive-technology or cross-browser certification. |
| Transfers and deletion | Real synthetic log and ZIP uploads, throttled progress, server wait, validation, duplicate guard, retry after injected HTTP errors, CSV and PDF handoff, Cancel, Escape and explicit deletion. No live GitHub import or Gemini request. |
| Security | Backend, CSP, dependency declarations and locks unchanged. The redacted publication scan found zero issues in 165 Git index entries and 45 restricted build files. Separate signature and metadata checks covered 24 gallery PNGs, the confirmation capture and recording where applicable. Binary checks do not inspect rendered text. |
| Blocked tools | Both npm audits and isolated pip-audit against the clean Windows freeze failed to reach their registries. Pinned Ruff 0.15.12 was unavailable locally and could not be retrieved. Run these three advisory checks and Ruff in a connected environment before publication. Main's previous CI does not verify this branch. |

## Measurements

Local Windows production builds, headless Chromium and isolated SQLite. Compare the prior documented baseline with the medians of three fresh browser benchmark runs. Initial bytes include the entry, preloaded runtime and theme initializer. Landing bytes include the interactive graph.

| Metric | Previous UI | Refinement |
| --- | ---: | ---: |
| Initial JavaScript, bytes | 252,610 | 255,137 |
| Landing JavaScript, decoded bytes | 580,608 | 586,926 |
| Landing graph detected by Playwright, ms | 586 | 977 |
| Overview through first chart, ms | 1,378 | 859 |
| Dependencies ready, ms | 134 | 119 |
| Code explorer ready, ms | 1,071 | 861 |
| Sample diff ready, ms | 1,174 | 1,188 |
| Minimap frame p95, ms | 16.8 | 16.7 |
| Heap after editor cycles, MiB | 20.29 | 20.37 |

The landing wait warranted a separate comparison. Five alternating launches of each local build gave 457 ms and 965 ms median Playwright waits. With a passive DOM observer in three more runs per build, the first node's visible style appeared at 430 ms and 465 ms. The wait therefore includes detection delay. Neither measure establishes when an individual user perceives the graph. Eight lens changes produced 226 frame intervals with a median of 16.7 ms and p95 of 16.8 ms. All settled in 450 to 483 ms. These short runs cannot establish hosted performance or long-term memory behavior.

## File inventory

- New controls in `frontend/src` comprise `LiquidTabs.tsx`, `Orbit.tsx`, `SplitConfirm.tsx`, `Transfers.tsx`, `optics.ts` and `optics.css`.
- Shared changes in `frontend/src` cover `api.ts`, `hooks.ts`, `main.tsx`, `monaco-core.ts`, `style.css`, `tokens.css` and `ui.tsx`. The public mark is in `frontend/public/mark.svg`.
- Screens in `frontend/src` include `Account.tsx`, `Architecture.tsx`, `Changes.tsx`, `Incidents.tsx`, `Intelligence.tsx`, `Landing.tsx`, `Logs.tsx`, `Overview.tsx`, `PullRequests.tsx`, `Repositories.tsx` and `Simulator.tsx`.
- Verification and notes are in `frontend/e2e/optics.spec.mjs`, `IMPLEMENTATION_STATUS.md` and this file. Review media stay outside Git.

For rollback, stop the preview, confirm a clean worktree, switch to `ui/living-architecture-2a` and rebuild the previous restricted UI following its theme review. No database migration is involved. Approval remains pending. Multi-language support and cinematic scenes have not started.
