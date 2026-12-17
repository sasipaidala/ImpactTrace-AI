# Security and data handling

## Phase 13.3 Gemini access and confidentiality

The Gemini provider boundary rechecks live authentication and current consent for every admitted attempt. A server-side immutable-account allowlist and Pages attestation restrict access to the eligible pilot. Preview and direct browser country headers cannot grant eligibility. Source review additionally requires an approved full-file digest, public visibility recheck and sensitive-pattern screening. Keep its hash allowlist empty until individual files are reviewed. Revocation gates new API responses and saved-report AI sections. [Detailed provider safeguards and limits](gemini-runtime.md)

| Boundary | Implementation |
| --- | --- |
| Uploaded source | Validate an in-memory ZIP without extracting paths. Reject unsafe entries, symlinks, encryption and oversized archives. Parse Python as text. |
| Outbound repository reads | Accept canonical GitHub repository URLs. Use an anonymous request or the caller's per-request token. The API never uses the operator diagnostic token. Archive redirects must match the exact repository and immutable commit. |
| User isolation | Validate the session and apply user ownership to repository, snapshot, job, incident and report queries. Demo accounts and data expire. |
| Credentials | Use Argon2 in production and scrypt in the offline local fallback. Access tokens expire after ten minutes. Refresh values are hashed, rotated and delivered through an HttpOnly cookie. |
| Email registration | Open signup requires server-side email proof. Six-digit OTPs use keyed digests and bounded persistent delivery and attempt limits. Only a verified challenge creates an account. Restricted production registration covers initiation, resend and verification. |
| Browser trust | Origin checks protect cookie-authenticated mutations. Pages proxies API calls at the same origin and serves a restrictive content-security policy. |
| Logs and reports | Redact common credentials, connection strings, tokens and email addresses prior to storage or export. CSV export neutralizes formula-prefixed cells. |
| AI | Eligible repositories require explicit opt-in for each request. Gemini receives a fixed topic, temporary evidence IDs and allowlisted numeric or Boolean facts and types. Requested evidence is selected locally from the question. Source code, source paths, log text, questions and credentials stay out of the prompt. The application renders only validated references and recorded evidence. Private repositories and ZIP imports use Local evidence. |
| Service cost | Bound source files, upload size, graph nodes, graph edges, API traffic, pending jobs and concurrent heavy work. Add per-snapshot limits for saved analysis and reports and cap active demo accounts. |

Treat all analyzed source, log messages, diff text and provider responses as untrusted. Avoid storing code or logs about systems without permission. Automated masking covers known patterns and can miss provider-specific or free-form secrets. Repository snapshots retain bounded source to support code exploration. Account owners can delete a connected repository and its associated data.

Production requires HTTPS, explicitly configured trusted origins and a TLS-enabled PostgreSQL connection. Deploy with a single API worker. Multiple replicas need shared limits and a separate durable queue. Administrator elevation is a trusted database operation. Registration creates developer accounts only.

The transactional email provider receives the recipient address and a short-lived code. It receives no password, authentication cookie, or repository information. Provider error bodies are discarded. Use a sender and secret stored server-side. See [authentication](authentication.md) for expiry, replay protection and the existing-account policy.

See the [application audit](security-audit.md) for verification and residual risks and the [threat model](threat-model.md) for role and object boundaries.

## Provider trust boundaries

Repository Health rechecks ownership on every operation and excludes demo accounts from network actions. GitHub calls use request-scoped credentials. Package verification requires a public repository and an inventory entry in its snapshot. OSV receives a known version only. Gemini receives anonymous facts without source, prompt text, paths or logs. Its validated references are resolved server-side and any prose is displayed as a hypothesis or observation. See [the provider verification guide](intelligence-verification.md).
