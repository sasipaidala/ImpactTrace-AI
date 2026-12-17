# ImpactTrace AI threat model

## Phase 13.3 Gemini threats

| Threat | Control and remaining exposure |
| --- | --- |
| Browser spoofing or direct Render access | The Pages Function copies only Cloudflare country metadata. The backend requires the shared proxy credential and a single well-formed country value. A compromised trusted proxy or leaked shared secret defeats this trust boundary. |
| Ineligible customers | Email-verified developer role, explicit operator approval, deny-by-default country allowlist, current consent and per-request permission. A VPN or proxy can obscure actual geography. Age and professional purpose are self-attested. |
| Data exfiltration and malicious repository text | Schema-shaped anonymous facts, independent source hash approval, public visibility recheck and sensitive-pattern screening. Arbitrary confidential content requires manual review. Provider text has no tool access or write path to the graph or source. |
| Budget bypass and interrupted generation | Atomic rolling counters and lease survive restarts. Cache reads still require the policy. A crash reserves the lease until it expires. An already dispatched request may finish at Google after consent is withdrawn. |

## Release trust boundary

The public Pages origin serves the application and routes API calls to one configured HTTPS Render origin. The edge replaces proxy headers with authenticated values and a platform-supplied client address. Render requires the proxy secret and validates the attributed address before applying API limits. Browser-origin checks protect cookie mutations, while workspace authorization still requires the session and resource ownership. Render liveness and readiness remain directly readable and return status only. Test hosted attribution, direct API rejection, outage handling and cookie scope during release.

Production signup defaults to disabled. Closed signup denies all callers before reading the registration payload or looking up an email. The enumeration finding remains applicable when open mode is enabled. The proposed runtime database role has explicit table grants and read-only access to the Alembic version, with migration credentials held separately by the operator.

Reviewed 11 December 2026. The intended deployment is Cloudflare Pages, one Render API process and Neon PostgreSQL. The Phase 9 runtime checks used loopback previews, synthetic fixtures and disposable SQLite databases.

## Assets and trust boundaries

| Asset | Entry point and data flow | Boundary and primary control |
| --- | --- | --- |
| Passwords, JWT signing key and sessions | Registration, sign-in, refresh, password change and sign-out | Passwords enter the API over HTTPS in deployment. The database stores Argon2id hashes and SHA-256 refresh hashes. The signing key stays server-side. The browser holds a short-lived JWT in memory and a refresh cookie scoped to authentication routes. |
| Private source, Git revisions, graphs and analysis history | ZIP or GitHub intake → validated source → static AST worker → immutable snapshot → graph, change analysis and source endpoints | The worker processes source as text. Authorization resolves ownership from repository to snapshot and child rows before returning data. |
| Incident data and reports | Log uploads → parsers and redaction → events and incident grouping → dashboard, CSV, JSON and PDF | Logs and results remain in the owned snapshot. Pattern-based redaction precedes storage and reporting. Known secret formats are covered, while custom secret formats require review of the submitted logs. |
| GitHub credentials and data | Authorized request → fixed GitHub API → pinned archive from the approved codeload host → size and archive validation | Public web requests use anonymous GitHub access. Private web requests use a caller-supplied credential in that request. Operator diagnostics keep their separate credential. |
| Engineering Assistant evidence | User question + owned snapshot → local facts → optional ranked references → locally composed reply | The question, source paths, code and log text stay local. Eligible external requests require fresh opt-in. The model returns reference ranks and has no tools. Runtime Gemini is disabled. |
| Database credentials, storage and audit records | API ↔ PostgreSQL over TLS at deployment. Operator ↔ direct database connection for migrations. | Credentials come from server-side configuration. Resource ownership is checked in application queries. Administrator role gates audit metadata. Production schema changes use the operator connection. |
| Service capacity | Public intake, demo seeds, scans, reports, exports and database writes | Request limits and concurrency limits protect a single process. Per-user job and source limits limit individual workspace growth. Global account and storage capacity remains a deployment concern. |

## Actors and attack surfaces

| Actor or untrusted input | Access or capability | Main risk and treatment |
| --- | --- | --- |
| Anonymous visitor | Public UI, health checks, sign-in, registration and demo request | Credential guessing, email enumeration and resource exhaustion. Throttle authentication and cap demo creation. Registration still immediately opens a workspace and reveals duplicate addresses by outcome. |
| Demo user | Own expiring seeded snapshot, logs, simulations, assistant and reports | Excessive anonymous writes and attempts to cross into developer workspaces. Demo boundaries and the same ownership checks apply. |
| Authenticated user | Own repositories, settings, exports and allowed GitHub access | Accidental publication of secrets or unauthorized uploads. Report redaction and explicit credentials reduce exposure. The operator remains responsible for secret handling and repository authorization. |
| Malicious authenticated user | Can choose IDs, paths, filenames, reports, queries, upload contents and prompts | Cross-account object access, privilege escalation, injection and availability pressure. Parameter binding, ownership predicates, format limits and text rendering enforce the boundary. |
| Administrator | Own workspace plus the audit metadata endpoint | A compromised administrator session exposes audit metadata. The role is set through a trusted database operation. Ordinary registration and settings cannot set it. |
| Compromised provider or malformed provider response | Can return metadata, references, archives, HTTP redirects or model results | Validate archive destination, commit binding and size. Validate model output against an allowlist of local evidence IDs. TLS and provider account controls remain external dependencies. |
| Repository source or proposed edit | Text, AST, paths, diffs, imports, comments and logs found in source | Static parsing, bounded graph results and literal rendering limit the effect of untrusted text. Source dependencies are never installed as part of analysis. |
| ZIP and log files | Multipart and compressed data, filenames, encodings, structured or free-form text | Reject unsafe archive entries and oversized inputs. Limit parser inputs and retained data. Redact known credentials and encode report and CSV output for the destination. |
| Malicious assistant prompt | Free-text local relevance input and optional ranking request | The prompt can affect local evidence selection. The external interface receives a fixed topic and anonymous facts. Local outputs link only to indexed paths in the selected snapshot. |

## API authorization matrix

Each signed-in account column applies to the target resource. Administrator privileges grant access to audit metadata. Workspace authorization still follows ownership. Anonymous object requests are denied with HTTP 401. Valid sessions requesting another account's resource receive HTTP 404 in the tested ownership routes. Role restrictions can deny HTTP 403 before an object lookup.

| API operation | Anonymous | Demo user | Repository owner | Other signed-in user | Administrator |
| --- | --- | --- | --- | --- | --- |
| Health and readiness | Available | Available | Available | Available | Available |
| Register, sign in, refresh, sign out, enter demo | Origin and operation checks | Same checks | Same checks | Same checks | Same checks |
| Profile, settings, password | Denied | Own theme and profile read | Own profile, theme and password | Own account | Own account |
| Overview and repository list | Denied | Own demo | Own workspace | Own workspace | Own workspace |
| ZIP and GitHub import or rescan | Denied | Denied | Own workspace, GitHub authorization as required | Own workspace only | Own workspace only |
| Retrieve branches or delete repository | Denied | Own branch state, deletion denied | Owned repo | Denied | Owned repo |
| Read or retry analysis job | Denied | Own jobs, eligible retry only | Owned job and repo | Denied | Owned job and repo |
| Architecture, dependencies, source and history | Denied | Own snapshot | Owned snapshot | Denied | Owned snapshot |
| Impact, simulation or PR evidence | Denied | Own impact and simulation | Owned snapshot. PR requires GitHub source | Denied | Owned snapshot |
| Log upload, list, CSV and sample ingest | Denied | Own logs and sample ingest | Owned logs and upload | Denied | Owned logs and upload |
| Incident list, detail or status update | Denied | Own snapshot and incident | Owned snapshot and incident | Denied | Owned snapshot and incident |
| Assistant | Denied | Own evidence | Owned evidence | Denied | Owned evidence |
| Create or list reports, PDF or JSON download, report deletion | Denied | Own report and snapshot | Owned report and snapshot | Denied | Owned report and snapshot |
| Audit metadata | Denied | Denied | Denied for developer role | Denied for developer role | Allowed |

The local test uses two isolated developer accounts, an isolated demo, an anonymous client and a developer elevated in the disposable database. It also checks that explicitly selected incident and change-analysis IDs must belong to the exact requested report snapshot. Hosted access logs, edge client attribution, database least privilege and behavior under realistic concurrency carry forward to the deployment review. See the [security audit](security-audit.md).


## Recovery abuse and replay

Recovery may be targeted for address discovery, email budget exhaustion or reset races. Real and shadow requests consume the same persistent budget. Provider delivery is outside the HTTP response path. Code and grant digests use independent purposes. A reset grant is single-use and bound to the prior credential. Password updates revoke existing sessions atomically. Hosted delivery and timing need separate verification. [Recovery design](authentication.md)
