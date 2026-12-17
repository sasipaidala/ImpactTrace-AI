# ImpactTrace AI

The [production website](https://impacttrace-ai.pages.dev/) uses the [Render API](https://impacttrace-ai.onrender.com/). The preserved submission baseline is commit `35dc7623914785554e7ad95710da0f847a23865e`, schema `0005), with Gemini disabled. Login and the public demo are the submission entry points. See [hosted evidence and limits](docs/release-readiness.md) and the [deploy and rollback guide](docs/deployment.md).

## Submission recording

1. Open the production site and enter the built-in checkout-service demo. Start in Architecture Intelligence, select a component, and open its source in Monaco. Keep the snapshot revision visible.
2. Open Workflow Architect and step through a static business workflow. Switch to a supported API sequence or data view and open its source evidence. Describe playback as static reconstruction.
3. Run a What-if pricing change, follow its dependency path, then open an incident and download an evidence report.
4. Show both themes or narrow the viewport. For an authenticated import, use a prepared Python or Java ZIP. Hosted GitHub imports can hit anonymous rate limits. Present Gemini as a restricted optional capability.


ImpactTrace AI links repository architecture, code changes and production incident evidence to an immutable revision. It helps an engineer answer what a function depends on, what a proposed change could affect, and which source locations an error actually points to.

| Engine | Reads | Produces |
| --- | --- | --- |
| RepoMind | Python, JavaScript, TypeScript, JSX, TSX, Java, C and C++ from an authorized GitHub or ZIP snapshot | Qualified symbols, directed dependencies, route and model hints, and circular paths |
| ImpactTrace | A component, proposed edit, unified diff or pinned Git revisions | Direct and indirect dependents, dependency paths, and a transparent risk score |
| IncidentBrain | Uploaded logs and supplied deployment events | Grouped errors, UTC timeline and source-linked candidate causes |

RepoMind uses Python AST, the TypeScript syntax parser for JS/TS and JSX/TSX, and pinned Tree-sitter grammars for Java, C and C++. It builds qualified-symbol, module and dependency relationships using NetworkX. ImpactTrace follows dependency paths from a proposed change against the selected snapshot. IncidentBrain correlates redacted logs and traceback locations with that revision. Static analysis supports investigation and leaves runtime behavior for independent verification.

The frontend uses React, TypeScript, Vite, React Flow, Monaco, Recharts and Motion. FastAPI and SQLAlchemy run with SQLite locally and PostgreSQL in the proposed hosted setup. Browser requests use a same-origin Pages Function in that setup. App sessions are revocable, refresh cookies are scoped to auth routes, repository access is owner-scoped, and analyses are bounded. Repository Health combines deterministic evidence with explicitly retrieved GitHub, PyPI, npm, Maven Central and OSV results. The Engineering Assistant can present separate Gemini semantic observations from anonymous facts after the provider is verified and enabled. Code Explorer can show a separate read-only Gemini proposal for verified, approved source. Connected synthetic verification passed with Gemini 3.1 Flash-Lite on Windows on 14 December 2026. Gemini remains disabled by default. See the [local acceptance guide](docs/intelligence-verification.md#start-the-verified-configuration-locally) for disposable SQLite startup and acceptance checks. Linux CI and hosted verification are pending.

## Explore the system

Follow a TypeScript caller to a FastAPI route in Architecture Intelligence, inspect the custom minimap, and open the linked code in Monaco. Repository Health shows the analyzed revision, GitHub freshness, dependency verification and separately labeled engineering recommendations. The landing page demonstrates dependency propagation using a synthetic React Flow graph and a short GSAP playback. The workspace preserves both themes, Liquid Tabs, Liquid Optics, transfers and Split Confirm.

- [Language and manifest capability matrix](docs/language-capabilities.md)
- [Provider verification, privacy and connected checks](docs/intelligence-verification.md)
- [Implementation status](IMPLEMENTATION_STATUS.md)

```mermaid
flowchart LR
  Snapshot[Immutable snapshot] --> Static[RepoMind static analysis]
  Static --> Evidence[Snapshot evidence]
  GitHub[GitHub] --> Verified[Timed verification]
  Registry[Registry and OSV] --> Verified
  Evidence --> Gemini[Gemini observations]
  Verified --> Gemini
  Evidence --> Health[Repository Health]
  Verified --> Health
  Gemini --> Health
```

### Current local captures

[Dependency playback](docs/screenshots/intelligence/dependency-ripple.png) · [Repository Health](docs/screenshots/intelligence/repository-health-dark.png) · [Architecture in Platinum Mocha](docs/screenshots/intelligence/architecture-light.png)

### Earlier interface captures

![ImpactTrace AI landing page with synthetic checkout-service evidence](docs/screenshots/phase6/landing-desktop-dark.png)

[Architecture and minimap](docs/screenshots/phase6/architecture-desktop-dark.png) · [Dependency Explorer](docs/screenshots/phase6/dependency-minimap-after.png) · [Monaco source navigation](docs/screenshots/phase6/code-desktop-dark.png) · [IncidentBrain](docs/screenshots/phase6/incidentbrain-desktop-dark.png)

## Local startup on Windows

Install Python 3.13 and Node.js 22.12 or newer. Use two PowerShell terminals from the project root.

**Terminal 1 — API**

```powershell
cd backend
npm.cmd ci --ignore-scripts --no-audit
py -3.13 -m venv .venv-clean
.\.venv-clean\Scripts\python.exe -m pip install -r requirements.txt
$env:APP_ENV = 'development'
$env:DATABASE_URL = 'sqlite:///./impacttrace.db'
$env:DIRECT_DATABASE_URL = ''
$env:ENABLE_AI = 'false'
.\.venv-clean\Scripts\python.exe -m alembic upgrade head
.\.venv-clean\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — UI**

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). The API health check is [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health). FastAPI serves [OpenAPI documentation](http://127.0.0.1:8000/docs) in development.

If the Windows launcher lacks the registration for Python 3.13, replace the first `py -3.13` command with your Python 3.13 executable. The frontend and API must use different ports. Use `npm.cmd` when PowerShell restricts `npm.ps1`.

Check that `backend/.venv-clean/pyvenv.cfg` says `include-system-site-packages = false`. The original workspace environment inherited workstation packages. See the [clean-runtime audit procedure](docs/security-audit.md#clean-runtime-advisory-commands) for testing and auditing in isolation.

### Email registration

New signups use a six-digit verification code before an account is created. The API sends through Brevo HTTPS when configured. The email challenge and account live in the server database. Existing accounts retain access and their previous verification status. The first hosted release keeps public signup closed. For a disposable local inbox check and the server settings, see the [email verification guide](docs/authentication.md).

### Same-origin local preview

After `npm.cmd ci` and `npm.cmd run build` in `frontend`, start this from `backend` in the development environment.

```powershell
$env:ALLOWED_ORIGINS = 'http://127.0.0.1:8765'
$env:APP_ENV = 'development'
$env:DATABASE_URL = 'sqlite:///./impacttrace-preview.db'
$env:ENABLE_AI = 'false'
.\.venv-clean\Scripts\python.exe -m uvicorn app.preview:app --host 127.0.0.1 --port 8765
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). Reloading the application requires the same host and port so cookies remain scoped correctly.

## Demo workflow

1. Select **Explore live demo**. The demo uses the same analysis and persistence code as the developer workspace.
2. Open **Architecture Intelligence** and select `store.pricing`. Its source code, relationships and revision identify the evidence.
3. Open **What-if simulator**, choose `store/pricing.py`, and select **Try sample fix**. Run the analysis and inspect the affected checkout function and API.
4. Open **Log explorer** and upload [checkout.log](backend/app/demo/checkout.log). Add an optional deployment timestamp of `2026-12-10 08:35 UTC`.
5. Inspect **ZeroDivisionError** in **Incidents**. Review its traceback frames, affected checkout path, and overlapping example commit.
6. Select **Incident report**, generate it, and download the PDF.

The demo fixture and history are synthetic. Demo accounts expire after eight hours. Production repository imports and incident uploads use the analysis engines on authorized input.

## Tests

See [implementation status](IMPLEMENTATION_STATUS.md) for the test totals, benchmark and verification limits of the current checkpoint. Earlier CI applies to its tested commit.

```powershell
# From backend
.\.venv-clean\Scripts\python.exe -m pip install -r requirements-dev.txt -r requirements-test.txt
.\.venv-clean\Scripts\python.exe -m pytest -q
.\.venv-clean\Scripts\python.exe -m ruff check app tests scripts alembic check_integrations.py

# From frontend
npm.cmd test
npm.cmd run lint
npm.cmd run build
```

Optional browser tests can use the Vite and API servers or the same-origin bundled preview. Use an isolated SQLite database with external AI disabled for the demo suite.

```powershell
# From frontend, after npm.cmd ci
npx.cmd playwright install chromium
npx.cmd playwright test
```

For reproducible browser runs, build the frontend and run `python -m scripts.verify_chromium` from `backend`. The runner starts a fresh SQLite preview per spec. The release report records current tests, advisory checks and bundle measurements. Route splitting keeps the editor, charting and workspace code deferred from the initial entry. [Release verification](docs/release-verification.md) · [Local performance measurements](docs/performance.md)

## Deployment and configuration

The intended deployment uses Cloudflare Pages with a same-origin API proxy, a Free Render web service and Neon PostgreSQL. The first release proposes closed public registration, existing authorized logins and the public demo. Hosted verification and a portfolio URL remain pending. [Deployment guide](docs/deployment.md) · [Release checklist](docs/release-checklist.md)

- [System architecture](docs/architecture.md)
- [Database design](docs/database-design.md)
- [Analysis methodology](docs/analysis-methodology.md)
- [API guide](docs/api-documentation.md)
- [Security and data handling](docs/security.md)
- [Phase 9 security audit and advisory status](docs/security-audit.md)
- [Threat model and API authorization matrix](docs/threat-model.md)
- [User guide](docs/user-guide.md)
- [Known limitations](docs/limitations.md)
- [Phase 8 live verification and remaining provider limitations](docs/live-provider-verification.md)

See [environment settings](.env.example) for configuration names. Keep credentials in environment settings or an ignored root `.env`.


## Password recovery

Verified developers can recover their password from sign-in while production registration is closed. A completed reset revokes existing sessions. See [authentication and live acceptance commands](docs/authentication.md), [deployment prerequisites](docs/deployment.md) and [release readiness](docs/release-readiness.md).
