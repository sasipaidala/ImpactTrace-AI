# API guide

The browser uses JSON routes under `/api/v1` and calls the same-origin proxy in development and deployment. Authenticated requests send `Authorization: Bearer <access_token>`. Registration, login, demo entry, refresh, logout and password changes require an explicitly allowed browser Origin. Tokens are returned to browser memory. The refresh session uses an HttpOnly cookie.

| Purpose | Routes |
| --- | --- |
| Availability | `GET /health`, `GET /ready` |
| Registration | `POST /auth/register`, `POST /auth/register/resend`, `POST /auth/register/verify` |
| Sessions | `POST /auth/{login,demo,refresh,logout,password}`, `GET /users/me` |
| Workspace preferences | `PATCH /settings`, administrator-only `GET /admin/audit` |
| Repositories | `GET /repositories`, `POST /repositories/github`, `POST /repositories/upload`, `DELETE /repositories/{repo_id}` |
| Analysis jobs | `GET /jobs/{job_id}`, `POST /jobs/{job_id}` for failed or interrupted jobs |
| Architecture and code | `GET /overview`, `GET /architecture/{snapshot_id}`, `GET /dependencies/{snapshot_id}`, `GET /sources/{snapshot_id}` |
| Changes | `GET/POST /impacts/{snapshot_id}`, `POST /simulations/{snapshot_id}`, `POST /pull-requests/{snapshot_id}`, `GET /history/{snapshot_id}` |
| Logs and incidents | `GET /logs/{snapshot_id}`, `POST /logs/{snapshot_id}/upload`, demo-only `POST /logs/{snapshot_id}/sample`, `GET /incidents/{snapshot_id}`, `GET/PATCH /incident/{incident_id}` |
| Explanations | `POST /assistant/{snapshot_id}` |
| Reports | `GET/POST /reports/{snapshot_id}`, `GET/DELETE /report/{report_id}` |

Open registration normally returns HTTP 202 with a pending challenge and no session. Verify the challenge through `/auth/register/verify`, then sign in. The three registration routes are all closed when `REGISTRATION_MODE=disabled`. See [email verification](authentication.md) for the request flow, limits and failure behavior.

Multipart uploads use the field `file`. Log uploads also accept a JSON text field `deployments` containing an array of timestamp and label objects. A GET on a report returns PDF by default. Use `?format=json` to preview its evidence sections. Log filters accept `q`, `severity`, `exception`, `from`, `to`, and `offset`. Use `format=csv` to export the filtered records.

Most errors have a JSON `detail` string and a meaningful HTTP status. Client code can retry interrupted jobs or temporarily unavailable services without changing the selected revision.


## Password recovery

The JSON POST routes below live under `/api/v1/auth/recovery`, require the configured origin and return `Cache-Control: no-store`.

| Route | Body | Success |
| --- | --- | --- |
| `/start` | `email` | HTTP 202, generic message, challenge ID and expiry and resend metadata |
| `/resend` | `challenge_id` | HTTP 202 with refreshed challenge metadata |
| `/verify` | `challenge_id`, `code` | HTTP 200 with `verified` and an opaque `reset_token` |
| `/reset` | `challenge_id`, `reset_token`, `new_password`, `confirm_password` | HTTP 200 with `reset` and `notification_requested` |

Send the reset token only in the JSON body. Expired or consumed authorizations return HTTP 410. [Recovery behavior](authentication.md)


## Workflow Architect

See the [Workflow Architect API and privacy contract](workflow-architect.md#api-and-privacy) for the snapshot-scoped GET, opt-in POST and import consent flag.
