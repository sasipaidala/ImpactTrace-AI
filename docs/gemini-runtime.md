# Phase 13.3 Gemini runtime and rollout

Phase 13.3 starts from `b2e1ca61c7e9d1a36fd4cbf16791e64d593d02b3`. GitHub Actions run `50055592491` passed the base, AI Linux and browser/publication jobs for that commit. Production now runs the verified `30c8b9ecd5fcd7155e0fc0a7a8ea95404f3bd3a6` release with schema `0006`. See the [production migration and acceptance record](production-0006-closure.md). Phase 13.3 requires schema `0006` even in Local Evidence Mode.

## Build and verify

From `backend` on Linux x86-64 with glibc 2.28 or later, use CPython `3.13.18` and Node `22.24.0`. The Phase 13.2 locks remain identical, including `google-genai==1.75.0` and shared pins.

```sh
python -m venv .venv
. .venv/bin/activate
npm ci --ignore-scripts --no-audit
python -m pip install --require-hashes --only-binary=:all: -r requirements-linux-ai.lock
python -m pip check
python -m scripts.check_native_runtime
```

The proposed future Render build command uses `backend` as the service root:

```sh
npm ci --ignore-scripts --no-audit && node -e "require('typescript')" && python -m pip install --require-hashes --only-binary=:all: -r requirements-linux-ai.lock && python -m pip check && python -m scripts.check_native_runtime
```

Keep the existing base installation with `requirements-linux.lock` for the current production build. Run Alembic against an explicitly approved direct PostgreSQL TLS endpoint during the migration. The application uses the pooled runtime URL separately. Locally verify `python -m alembic upgrade head` and `python -m alembic check` on disposable databases only. `0006` adds `gemini_consents` and `gemini_quota`. Downgrading drops both tables and erases the stored AI consents and quota history. Plan schema rollback with the service version because readiness requires the exact revision. [Render Python version settings](https://render.com/docs/python-version)

## Proposed production configuration

| Setting | Runtime-only review and any separately approved pilot |
| --- | --- |
| `ENABLE_AI`, `GEMINI_SEMANTIC_VERIFIED` | Keep both `false` for review and runtime-only rollout. A future approved pilot requires both `true`. |
| `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL` | Set both to `gemini-3.1-flash-lite`. The provider boundary accepts only this model, with no paid fallback or grounding. |
| `GEMINI_API_KEY` | Leave unset until an approved pilot. Use a Gemini Developer API restricted server secret from the Free project. Keep the key out of Pages and logs. |
| `GEMINI_ELIGIBLE_DEVELOPERS` | Default false. Enable for the approved rollout to all active, email-verified developer accounts. The country gate, age and professional attestations, consent, and quotas still apply. |
| `GEMINI_APPROVED_ACCOUNT_IDS` | Default empty. A pilot lists only operator-approved immutable developer account IDs, separated by spaces. The account must also be active and email-verified. |
| `GEMINI_ALLOWED_COUNTRIES` | Default empty. A pilot lists only explicitly approved two-letter countries separated by spaces, within the built-in subset AU, CA, IN, JP, NZ, SG, US. |
| `GEMINI_APPROVED_FILE_HASHES` | Default empty. Leave unset for typed evidence only. A future approval authorizes the exact reviewed full public file digest, with a separate per-request source disclosure confirmation. |
| `PAGES_PROXY_SECRET` | Keep the existing shared secret between the production Pages Function and Render. Verify it is available only to those services. |

Use the existing single-worker Render startup. The Pages Function takes the country from Cloudflare `request.cf.country`, discards browser-provided country headers and passes an internal header under the existing proxy credential. The backend consumes it only after production proxy authentication and rejects absent, duplicated and disallowed country metadata for Gemini. It stores no country in the AI consent or usage tables. The site remains available in local evidence mode. [Cloudflare Request documentation](https://developers.cloudflare.com/workers/runtime-apis/request/)

## Access, data and quotas

Contextual actions use `POST /api/v1/repository-health/{snapshot_id}` with `stage: "semantic"`, explicit `external: true` and a `context` object. A context selects architecture, dependency relationships, a code symbol or line range, a saved impact/simulation/PR result, an incident, a workflow/step, or repository health. IDs and lines are resolved against the caller's owned snapshot. The same boundary applies to contextual questions in Engineering Assistant. A normal retry reuses identical cached evidence. An explicit regenerate request consumes the existing quota if it reaches Gemini.

The provider sees allowlisted categories and counts with opaque citation IDs. Source locations are attached after response validation. Python line ranges can include static AST counts. Other languages use recorded graph evidence. Log Explorer explains saved incident groups, and the model receives no log messages. Package guidance uses confirmed advisory counts and update categories when a registry check is available. Use the linked deterministic records for exact versions, paths and advisories. Workflow explanations are based on static candidates, with no claim about runtime order or latency.

PDF reports can include saved interpretations by explicit opt-in. The download rechecks the existing policy, and revocation hides included interpretations in subsequent downloads. Provider observations remain separate from deterministic report sections.

- In Settings, eligible users separately confirm age 18 or older, professional or business purpose, and the current privacy notice. The account record stores only its ID, accepted policy version and time. Each generation action needs fresh request consent. Revocation removes the grant and prevents new requests and further access to stored interpretations from the application, including AI sections in saved reports. It cannot recall previously exported results or bytes already sent.
- GitHub imports and ZIP scans produce static workflows. Workflow Architect enrichment requires a new authorized request in the Workbench. Demo and legacy diagnostic generation cannot bypass the application policy.
- Gemini receives bounded project-independent categories, numeric facts and anonymous evidence references. Raw source review requires a public GitHub snapshot, a reviewed full-file SHA-256 digest, a verified current public GitHub response and a short excerpt that passes sensitive-pattern checks. Private source and ZIP excerpts are never sent. Output is validated and remains a separate interpretation. Applying a proposed edit still requires the existing local What-if handoff.
- The atomic database ledger shares 20 attempts per rolling 24 hours globally, six per rolling minute globally and two per rolling minute per account. A lease serializes generation and expires after 120 seconds if a process crashes. Provider availability and rate failures trigger a 60-second cooldown. The next admission prunes expired entries and removes account linkage from entries older than one minute. The SDK performs one attempt per call and uses a 12-second transport timeout. Input content is capped at 10,000 UTF-8 bytes plus fixed instructions and schema. Per-route output caps range from 500 to 3,200 tokens. These caps do not meter Google input tokens. AI Studio reported 15 RPM, 250,000 input TPM and 500 RPD for the Free project. Use the dashboard to recheck entitlement before a pilot. [Gemini rate limits](https://aistudio.google.com/docs/rate-limits) · [Gemini pricing](https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite)

## Activation gates

1. Run the unchanged CI workflow on the exact Phase 13.3 commit. Review native locked installation, dependency audits, SQLite migration and disposable PostgreSQL compatibility. Run or review a fresh `0006` upgrade and a `0005` to `0006` upgrade on disposable TLS PostgreSQL.
2. Confirm the deployed Pages environment supplies trustworthy country metadata, covers all Gemini routes and cannot be bypassed at Render. Test missing and spoofed country values, access from disallowed regions, direct requests, revocation and disabled flags on approved isolated infrastructure before a production decision.
3. The provider requires adult use and professional or business purposes. Keep the API client away from minors and exclude the EEA, Switzerland, the UK and unsupported regions from the unpaid pilot. IP geography can misclassify VPNs, proxies, roaming and shared egress. Adult and professional declarations are self-attested. Operator review, current regional and legal obligations and any additional eligibility checks remain a release decision. These technical gates cannot establish legal compliance. [Gemini API Additional Terms](https://aistudio.google.com/docs/terms) · [Supported regions](https://aistudio.google.com/docs/available-regions)
4. Review consent wording and any separately authorized source allowlist before activation. Free inputs and outputs may be used for improvement and reviewed by humans. Detection cannot reliably classify arbitrary confidential content, so approve source only after manual data review. Keep billing disabled. A later connected acceptance with synthetic or approved non-sensitive typed evidence requires separate approval. Phase 13.3 sends zero live Gemini requests. [Google's use of unpaid-service data](https://aistudio.google.com/docs/terms#data-use-unpaid)

## Phase 13.3 local verification

Windows passed 168 backend tests, 15 frontend unit tests, 58 Chromium scenarios, Ruff, ESLint, TypeScript checking and the production build. Disposable SQLite migration tests and the Windows native-parser ABI probe passed. A fresh loopback PostgreSQL TLS cluster upgraded through 0005 to 0006 with no Alembic drift. The documented least-privilege grants passed consent creation and revocation, cross-transaction concurrency denial and durable quota rejection. The 47 application Python pins and both npm lockfiles returned no known vulnerabilities. Exact-commit native Linux CI remains pending. No live Gemini, Brevo or Neon requests were used for this phase.
