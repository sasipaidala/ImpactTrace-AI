# Repository intelligence and provider verification

## Current verification status

The Google Gen AI SDK 1.75.0 is installed in the reviewed Windows environment. The existing key was present. The latest application verification probe reached SDK initialization and classified model discovery as a DNS failure. No live hybrid findings or serving model were obtained. Keep both Gemini gates disabled. Prior direct Gemini responses and prior 503/504 adapter failures belong to the previous checkpoint.

The public GitHub repository used for prior ingestion verification failed DNS lookup during this run. npm and OSV returned unavailable in the current environment. Tests use controlled provider responses for GitHub comparison and CI partial failure, exact OSV version matching, registry failure, Gemini structured validation and provider payload minimization. The checked project does not enable semantic generation.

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

The application limits Gemini to one semantic request at a time and shares a process-local generation budget of twenty attempts over 24 hours, six over one minute, and two per user over one minute. Known provider failures cause a sixty-second cooldown. Component facts are bounded to twelve entries with a maximum model output of 1,600 tokens. GitHub and package actions have an independent process-local budget and one in-flight verification. Counters reset on service restart. The operator API key stays server-side. Source review shares the same attempt budget and concurrency slot. It does not call tools or execute source. Review proposals are presented as a read-only Monaco comparison. An explicit What-if handoff creates a local working copy for another static analysis. A successful probe does not persistently change settings.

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

## Start the verified configuration locally

Run from the candidate checkout. The existing clean environment already contains the parser wheels and the Google Gen AI SDK. The script reads only the provider settings from the private file, and starts the API with a disposable SQLite database. Run with `$activate = 'false'` until the connected probes return validated observations and AI Studio shows the Free tier and available quota. The existing kill switch remains `ENABLE_AI=false`.

```powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\backend'
$py = 'D:\ImpactTrace-AI\backend\.venv-clean\Scripts\python.exe'
$env:IMPACTTRACE_PROVIDER_ENV = 'D:\ImpactTrace-AI\.env'
$activate = 'false'
$env:ENABLE_AI = $activate
$env:GEMINI_SEMANTIC_VERIFIED = $activate
$env:APP_ENV = 'development'
$env:DIRECT_DATABASE_URL = ''
$env:DATABASE_URL = 'sqlite:///' + (Join-Path $env:TEMP ('impacttrace-local-' + [guid]::NewGuid() + '.db')).Replace('\','/')
@"
import os
from dotenv import dotenv_values
import uvicorn
values = dotenv_values(os.environ["IMPACTTRACE_PROVIDER_ENV"])
for field in ("GEMINI_API_KEY", "GEMINI_MODEL", "GEMINI_FALLBACK_MODEL"):
    if values.get(field):
        os.environ[field] = values[field]
uvicorn.run("app.main:app", host="127.0.0.1", port=8000)
"@ | & $py -
```

Start the UI in a separate PowerShell terminal.

```powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\frontend'
npm.cmd run dev -- --host 127.0.0.1
```

Exact bundled synthetic pricing source is eligible for component review in an authenticated developer workspace. Optional public source approval uses space-separated SHA-256 values of the complete UTF-8 text retained by the immutable snapshot in `GEMINI_APPROVED_FILE_HASHES`. A reviewer must inspect the file before approving it. Being publicly accessible never establishes approval by itself. Private GitHub source and unapproved ZIP content stay local. Approval permits an explicit review request for the selected snippet and never permits writes or code execution.
