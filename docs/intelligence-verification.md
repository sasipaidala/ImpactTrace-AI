# Repository intelligence and provider verification

## Phase 13.3 generation policy

The connected Gemini commands below describe historical checks. Phase 13.3 requires operator approval, trusted country, current consent and an explicit application request for all generation. Legacy CLI probes cannot generate directly. Public-provider diagnostics and deterministic evidence are still available. [Phase 13.3 verification and future acceptance gates](gemini-runtime.md)

## Current verification status

The user completed the connected verification from normal Windows PowerShell on 14 December 2026. [ImpactTrace_Verification_Report.txt](https://chatgpt.com/library?file_id=libfile_746201ef8eb481918efd51ff01279e4c&account_id=personal) records the results. Earlier sandbox DNS failures and provider 503/504 results describe prior attempts.

| Case | Connected Windows result |
| --- | --- |
| GitHub intelligence | Analyzed and remote revisions matched at `6a99e4a9f13ceba64fc60ce76e0d5439610e2aab`. Commits, pull requests, releases, tags, CI status and check runs were verified. |
| Registry and OSV | PyPI, npm, Maven Central and OSV requests succeeded. OSV returned advisory records for the queried lodash and Spring Core versions. The httpx query returned no observations. These results apply only to the queried package/version evidence and establish neither an installation nor absence of vulnerabilities. |
| Java / `spring-guides/gs-rest-service` | 22 components, 2 edges. PR #190 comparison passed with 6 changed files and 0 affected components. Authentication, ownership isolation, source navigation, architecture, impact, simulation, reports and history passed. |
| C / `uNetworking/uSockets` | 720 components, 336 edges. Workspace smoke passed. PR stage skipped because no PR number was supplied. |
| C++ / `p-ranav/argparse` | Expected HTTP 422. `test/doctest.hpp` was above the 256 KiB per-file limit. The limit remains unchanged. Local C++ fixture coverage passed previously. A successful live C++ import remains separate. |

Configured, requested and serving model were all `gemini-3.1-flash-lite` using Google Gen AI SDK `1.75.0` and Python `3.13.2`. The synthetic tests ran through application routes.

| Scenario | Result | Elapsed |
| --- | --- | ---: |
| Architecture | Passed | 1,427 ms |
| Dependency updates | Passed | 2,367 ms |
| Change impact | Passed | 2,426 ms |
| Source review | Passed with a structured improvement proposal, supporting evidence, recommendations, expected benefits, possible side effects and verification suggestions | 4,619 ms |

The user confirmed the Free tier and reported paid billing and paid overage disabled. AI Studio displayed 15 requests per minute, 250,000 tokens per minute and 500 requests per day on 14 December 2026. These are dated project limits. The normal application startup in the report kept Gemini disabled. Local interactive acceptance with Gemini enabled and production activation remain separate.

## What providers receive

| Provider | Scope |
| --- | --- |
| GitHub | Repository, ref and authorized request-scoped read credential if required. Responses contain repository timestamps and bounded summaries. No operator token in the web request path |
| PyPI, npm and Maven Central | Public package name after explicit verification. Only public GitHub repositories are eligible |
| OSV | Package ecosystem, name and exact npm lock version or Python declaration pin. A Python pin describes a declaration, and installed versions remain unknown |
| Gemini semantic mode | Fixed topic, bounded typed facts, anonymous references and verified version or advisory counts. Question text, identifiers, paths and raw logs stay local |
| Gemini source review | Explicit developer consent, a bounded component span and a fixed topic. Only the exact bundled synthetic sample or operator-approved public source by file SHA-256 qualifies. The server rechecks public visibility. Raw private source and unapproved content stay local |

Gemini output is validated as structured observations with priority, citation, recommendation and a suggested verification step. The server maps IDs back to the selected snapshot or a timestamped package result. Provider prose remains an observation or hypothesis. The graph, static risk calculations and captured incident records stay immutable. No generated code is executed and the semantic engine has no tool execution capability.

Provider results are process-local, scoped by owner and snapshot, and stored in a bounded cache. Available results become part of a combined report when it is generated. Live records can expire from Repository Health while previously generated reports retain their contents.

Google documents potential use and human review of unpaid API inputs and outputs. Use approved non-sensitive data. Free entitlements are model- and project-dependent. Check AI Studio for the specific project before enabling or probing generation. Keep billing and paid overage disabled. The operating limits here are application ceilings, not Google quota guarantees.

- [Gemini API terms](https://ai.google.dev/gemini-api/terms)
- [Gemini rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)
- [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output)
- [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing)
- [GitHub commit comparisons](https://docs.github.com/en/rest/commits/commits#compare-two-commits)
- [PyPI JSON API](https://docs.pypi.org/api/json/)
- [OSV version query](https://google.github.io/osv.dev/post-v1-query/)

## Connected verification from PowerShell

From the reviewed checkout, use the existing clean environment. These commands keep credentials out of the console and leave the runtime configuration unchanged. Only run the Gemini command against a confirmed free-quota project with no paid overage. The hybrid script sends requests through the real Repository Health application route, using a disposable database and locally generated evidence. A run without `--confirm-free` only lists eligible models. Account-level quota is confirmed in [AI Studio](https://aistudio.google.com/rate-limit), which the public SDK discovery call does not prove.

```powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\backend'
$py = 'D:\ImpactTrace-AI\backend\.venv-clean\Scripts\python.exe'
& $py -m scripts.verify_intelligence --public-github 'https://github.com/Srihari20014/QR-Code-and-Digital-Business-Card-Generator'
& $py -m scripts.verify_workspace --github-repo 'https://github.com/spring-guides/gs-rest-service' --branch main --pr 190
& $py -m scripts.verify_workspace --github-repo 'https://github.com/uNetworking/uSockets'
& $py -m scripts.verify_workspace --github-repo 'https://github.com/p-ranav/argparse'
& $py -m scripts.verify_hybrid --env 'D:\ImpactTrace-AI\.env'
# Run the following only after confirming the project is Free with quota available and no paid billing.
foreach ($topic in @('architecture','dependency updates','change impact','source review')) {
    & $py -m scripts.verify_hybrid --env 'D:\ImpactTrace-AI\.env' --confirm-free --topic $topic
    if ($LASTEXITCODE -ne 0) { break }
}
```

After the provider check succeeds, confirm the normal developer workflow on an authorized non-sensitive public snapshot. Test Repository Health and Engineering Assistant separately. Compare the requested model and serving model. Record timestamps, reviewed observations, citations, provider limits and any failures before setting both `ENABLE_AI` and `GEMINI_SEMANTIC_VERIFIED` in the server environment. Disable `ENABLE_AI` to stop external generation.

The application limits Gemini to one semantic request at a time and shares a process-local generation budget of twenty attempts over 24 hours, six over one minute, and two per user over one minute. Known provider failures cause a sixty-second cooldown. Component facts are bounded to twelve entries with a maximum model output of 1,600 tokens. GitHub and package actions have an independent process-local budget and one in-flight verification. Counters reset on service restart. The operator API key stays server-side. Source review shares the same attempt budget and concurrency slot. It does not call tools or execute source. Review proposals are presented as a read-only Monaco comparison. An explicit What-if handoff creates a local working copy for another static analysis. A successful probe does not persistently change settings. The warning “The Gemini request budget is busy or exhausted. Showing local evidence.” can come from local budgets or their cooldown before a provider request is attempted. During acceptance, wait for the one-minute window after two attempts by the same user. If the rolling daily allowance of twenty attempts is exhausted, wait for those attempts to age out. The separate in-flight slot can also be busy. Repository Health and the Engineering Assistant keep their local evidence.

## Connected dependency checks

Use normal PowerShell with access to npm, PyPI and the advisory service. Windows verification does not replace native Linux verification of `requirements-linux.lock`.

```powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\frontend'
npm.cmd audit --audit-level=low
npm.cmd audit --omit=dev --audit-level=low

Set-Location '..\backend'
npm.cmd audit --audit-level=low
$tools = Join-Path $env:TEMP ('impacttrace-checks-' + [guid]::NewGuid())
py -3.13 -m venv $tools
$check = Join-Path $tools 'Scripts\python.exe'
& $check -m pip install -r requirements-dev.txt pip-audit==2.10.1
& $check -m ruff check app tests scripts alembic check_integrations.py
& $check -m pip_audit --strict -r requirements.txt
```

## Start the verified configuration locally

Run from the candidate checkout. The existing clean environment already contains the parser wheels and the Google Gen AI SDK. The script reads only the provider settings from the private file, and starts the API with a disposable SQLite database. The commands enable Gemini only for this local API process. Use the same verified Free project and confirm current quota before starting. Set `ENABLE_AI=false` and restart the local API to stop external generation.

```powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\backend'
$py = 'D:\ImpactTrace-AI\backend\.venv-clean\Scripts\python.exe'
$env:IMPACTTRACE_PROVIDER_ENV = 'D:\ImpactTrace-AI\.env'
$env:GEMINI_MODEL = 'gemini-3.1-flash-lite'
$env:GEMINI_FALLBACK_MODEL = 'gemini-3.1-flash-lite'
$env:ENABLE_AI = 'true'
$env:GEMINI_SEMANTIC_VERIFIED = 'true'
$env:APP_ENV = 'development'
$env:ALLOWED_ORIGINS = 'http://127.0.0.1:5173'
$env:DIRECT_DATABASE_URL = ''
$env:DATABASE_URL = 'sqlite:///' + (Join-Path $env:TEMP ('impacttrace-local-' + [guid]::NewGuid() + '.db')).Replace('\','/')
@"
import os
from dotenv import dotenv_values
import uvicorn
values = dotenv_values(os.environ["IMPACTTRACE_PROVIDER_ENV"])
key = values.get("GEMINI_API_KEY")
if not key:
    raise SystemExit("GEMINI_API_KEY is missing from the provider environment file.")
os.environ["GEMINI_API_KEY"] = key
uvicorn.run("app.main:app", host="127.0.0.1", port=8000)
"@ | & $py -
```

Start the UI in a separate PowerShell terminal.

```powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\frontend'
$env:VITE_API_BASE_URL = ''
$env:VITE_REGISTRATION_MODE = 'open'
npm.cmd run dev -- --host 127.0.0.1
```

Exact bundled synthetic pricing source is eligible for component review in an authenticated developer workspace. Optional public source approval uses space-separated SHA-256 values of the complete UTF-8 text retained by the immutable snapshot in `GEMINI_APPROVED_FILE_HASHES`. A reviewer must inspect the file before approving it. Being publicly accessible never establishes approval by itself. Private GitHub source and unapproved ZIP content stay local. Approval permits an explicit review request for the selected snippet and never permits writes or code execution.

## Gemini-enabled local acceptance

- Import an authorized non-sensitive public repository. Check the analyzed revision and refresh the external evidence.
- Use Repository Health and Engineering Assistant to request architecture observations. Check the displayed requested and serving model, then follow the cited source references.
- Check a dependency recommendation and a recorded change-impact explanation. Verify the advisory or version evidence and distinguish static impact from provider interpretation.
- With approved source such as the exact synthetic pricing sample, request a Monaco improvement. Preview the read-only diff, transfer it to What-if, and check that it changes only the working copy.
- Confirm a demo session and unapproved or confidential source cannot request source review. Check that a provider failure remains visible while deterministic findings stay accessible. Use a controlled local failure or fixture and avoid exhausting provider quota.

The connected CLI scenarios passed. Record this interactive acceptance separately after running it.


## Application quota and reuse

The limits remain six attempts per rolling minute globally, two per rolling minute per account and 20 per rolling 24 hours per process. Fallback attempts consume another slot. Provider congestion and transport errors cause a 60-second cooldown. The notice identifies the applicable window and gives an approximate retry time. Semantic generation and source review share one slot. The older local diagnostic ranking route shares the request budget and runs outside that slot.

Semantic, ranking and source-review output limits are 1,600, 500 and 3,200 tokens, respectively. Semantic input is bounded to 12 typed evidence rows. Approved source excerpts are bounded to 80 lines and 3,000 bytes. The app has no independent tokens-per-minute meter. Semantic reuse is owner- and snapshot-scoped and accounts for topic, model, selection and full evidence provenance. Passive health reads use local or cached evidence. Confirm project quota in AI Studio before hosted activation. [Google rate limits](https://aistudio.google.com/docs/rate-limits)

The published terms impose age, purpose and geographic restrictions, including paid-service requirements for API clients made available in the EEA, Switzerland or the United Kingdom. Production Gemini remains disabled pending an eligible rollout. [Google Gemini terms](https://aistudio.google.com/docs/terms)


## Workflow Architect

Workflow interpretation uses the same quota and provider slot as semantic generation. It sends anonymous workflow references and typed counts from eligible public GitHub snapshots after explicit consent. [Workflow evidence contract and verification](workflow-architect.md)
