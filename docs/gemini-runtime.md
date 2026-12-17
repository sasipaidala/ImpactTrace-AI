# Phase 13.2 Gemini runtime

The candidate adds an optional hash-locked Gemini runtime. The hosted baseline is `35dc7623914785554e7ad95710da0f847a23865e` at Alembic `0005`. The operator reported passing hosted OTP registration, password recovery, Python ZIP analysis and Java ZIP analysis. Anonymous GitHub ingestion encountered upstream rate limiting. The Phase 13.2 checkpoint is `checkpoint/pre-phase-13-2`. Production stays on the existing build with `ENABLE_AI=false`.

## Install and verify

From `backend` on Linux x86-64 with glibc 2.28 or later, use the repository's CPython `3.13.18` and Node `22.24.0`. The optional lock includes the 36 base runtime pins and adds 11 AI packages, including `google-genai==1.75.0`. Keep both lockfiles together.

```sh
python -m venv .venv
. .venv/bin/activate
npm ci --ignore-scripts --no-audit
python -m pip install --require-hashes --only-binary=:all: -r requirements-linux-ai.lock
python -m pip check
python -m scripts.check_native_runtime
```

The repository's existing non-AI install remains `python -m pip install --require-hashes --only-binary=:all: -r requirements-linux.lock`. On Windows, Phase 13.2 downloaded all 47 Linux wheels, matched their SHA-256 digests to exact PyPI release metadata, validated dependency and extra markers for Linux CPython 3.13, and resolved the entire lock offline with hash checking and wheels required. The Linux installation command above is the CI acceptance command. Native Linux execution remains pending on the exact commit. This workstation has no registered WSL distribution or running Docker Linux engine. [PyPI JSON API](https://docs.pypi.org/api/json/)

The proposed Render build command, for a separately reviewed rollout with `backend` as the service root, is:

```sh
npm ci --ignore-scripts --no-audit && node -e "require('typescript')" && python -m pip install --require-hashes --only-binary=:all: -r requirements-linux-ai.lock && python -m pip check && python -m scripts.check_native_runtime
```

Use a single worker to preserve the process-local sharing of the generation budget. Render's Python environment pin takes precedence over the repository version file. [Render Python version settings](https://render.com/docs/python-version)

| Setting | Preparation or activation value |
| --- | --- |
| `PYTHON_VERSION`, `NODE_VERSION` | `3.13.18` and `22.24.0` on Render. |
| `ENABLE_AI`, `GEMINI_SEMANTIC_VERIFIED` | Both `false` during preparation and any approved runtime-only rollout. Both `true` only after the activation gates pass and approval is recorded. |
| `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL` | Set both to `gemini-3.1-flash-lite` on the server for the future activation. Identical IDs are deduplicated and keep requests on the verified model. |
| `GEMINI_API_KEY` | Leave unset for runtime-only verification. For an approved connected check or activation, inject the restricted Free project key as a server secret. Keep it out of Pages, logs, commands, reports and Git. |
| `GEMINI_APPROVED_FILE_HASHES` | Leave unset. Review any future public source allowlist separately. |

Existing production settings and the Render Blueprint are outside this change. The app's limits remain six generation attempts per minute, twenty per rolling day and two per account per minute, with a sixty-second provider cooldown. Those counters are process-local and reset on restart. The operator confirmed Free project limits of 15 requests/minute, 250,000 input tokens/minute and 500 requests/day for this model. Recheck the actual project before connected acceptance. [Gemini rate limits](https://aistudio.google.com/docs/rate-limits)

## Eligibility and remaining acceptance gates

1. Pass the exact-commit `linux-gemini-runtime` job. It installs and audits the hash-locked runtime, exercises the Java, C and C++ parser ABI and the TypeScript worker, migrates disposable SQLite and queries disposable PostgreSQL through the binary driver. It also constructs and closes the SDK client offline with a placeholder. The existing backend suite covers mocked provider failure, quota, consent and evidence handling.
2. Before enabling an AI feature, restrict it server-side to an eligible audience. Confirm the operator and users are in currently supported regions. Exclude EEA, Switzerland and UK users from the Free Gemini client because Google requires Paid Services when making an API client available there. Derive location from a trusted access path, deny unknown locations and test that direct requests cannot bypass the restriction. Render's region alone cannot establish user eligibility. [Gemini API Additional Terms](https://aistudio.google.com/docs/terms) · [Supported regions](https://aistudio.google.com/docs/available-regions)
3. Restrict access to a verified adult professional or business audience. Google requires users of the API to be at least 18 and bars API clients directed toward or likely to be accessed by minors. Verify that demos, anonymous traffic and ineligible accounts cannot trigger Gemini. Phase 13.2 adds no age, geography or professional-use enforcement. Keep the publicly reachable application in deterministic mode until these controls are in place and tested. [Gemini API Additional Terms](https://aistudio.google.com/docs/terms)
4. Update the pre-consent notice to explain Google's use of eligible Free inputs and outputs for service and model improvement and possible human review. Validate server-side that eligible requests contain only bounded, non-sensitive approved evidence. Preserve per-snapshot consent and block private repositories, ZIP source, credentials, raw logs and personal or confidential content. Review source-sharing routes separately before enabling them. Validate citations and keep the deterministic fallback available for ineligibility, missing SDK, exhausted quota and provider failure. [Gemini API Additional Terms](https://aistudio.google.com/docs/terms#data-use-unpaid)
5. After separate approval, verify the candidate's runtime with both AI flags off using an isolated environment. After rechecking Free status and disabled billing, make a single connected acceptance check with synthetic or approved non-sensitive public evidence, verify the requested and serving model, then verify reuse of the cached result and deterministic behavior for an unavailable provider. Keep production disabled until that evidence and the eligibility controls have been reviewed. The rollback switch for generation is `ENABLE_AI=false`. Restoring the current Render build uses the base lock.

## Phase 13.2 verification

Windows CPython `3.13.2` passed `pip check` in a fresh environment with the locked application versions and the platform-required Windows dependency `tzdata`. FastAPI import, real SDK construction without provider traffic, the TypeScript parser fixture, native parser ABI checks and a query and fresh Alembic upgrade on disposable PostgreSQL over TLS passed. Alembic reported `0005 (head)` with no schema drift.

The backend suite passed 146 tests. The 14 frontend unit tests, 57 Chromium tests, restricted-signup smoke, Ruff, ESLint, TypeScript checking, both production builds and npm audits passed. The 47 exact Linux application pins returned no known vulnerabilities in the public Python advisory scan. Phase 13.2 sent zero Gemini requests.
