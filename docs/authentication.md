# Email verification and accounts

Registration with email verification has three public POST endpoints under `/api/v1/auth`. Requests must come from an allowed origin.

| Endpoint | Result |
| --- | --- |
| `/register` | Validates and normalizes the email, hashes the password with the existing password hasher and creates a pending registration. Returns HTTP 202, an opaque challenge ID, provider acceptance status and expiry and resend timestamps. |
| `/register/resend` | Accepts the challenge ID and reserves a delivery slot before contacting Brevo. The prior code remains valid after an unsuccessful delivery attempt, subject to its original expiry. A confirmed resend replaces it. |
| `/register/verify` | Accepts the challenge ID and six-digit code. A successful database transaction consumes the challenge and inserts the verified developer account. The user then signs in. |

An open registration window applies to all three endpoints. A pending registration has no account session or protected resource access. A duplicate email gets the same pending workflow. The existing account stays intact if the mailbox owner completes that workflow. An abandoned registration does not reserve the address. Users' canonical emails are lowercased, trimmed and unique. Historical accounts and separately provisioned developers retain access with `account_status=legacy` and a blank `email_verified_at`. This migration assigns no email verification to an existing account. New verified accounts have `account_status=active` and a verification timestamp.

## Limits and retention

| Control | Default |
| --- | --- |
| Code | Six cryptographically random digits, five-minute expiry, capped by the registration expiry |
| Registration flow | 15 minutes, at most five failed code comparisons |
| Resend | At least 60 seconds between delivery attempts, at most three resends per flow |
| Per-email sends | Four per rolling 15 minutes and eight per rolling 24 hours |
| Per-IP sends | Twelve per rolling 15 minutes |
| Global sends | Ten per rolling minute and 150 per rolling 24 hours |

Codes are kept as HMAC-SHA256 digests keyed by an independent server secret. The server checks them in constant time. A database write lock serializes attempts and quota reservations, including concurrent OTP verification. Global, email and IP delivery counters survive process restarts and count failed sends. Expired records and old delivery reservations are cleaned in bounded batches at startup and on delivery traffic. Consumed challenges immediately shed the password hash and personal fields. They remain unavailable for replay. Email and IP ledger keys are HMAC digests. Keep the OTP secret stable for pending registrations. A rotation invalidates outstanding codes and changes the email and IP ledger keys.

## Set up Brevo for local acceptance

1. Create or use an approved Brevo Free account. Confirm that transactional sending is active and confirm the current email credits in the account. Verify the chosen sender and authenticate its sending domain using the DNS records Brevo supplies. Use a sender you control and a recipient mailbox you are authorized to test.
2. Create a server-side Brevo API key. Enter it in the masked PowerShell prompt below. Keep it out of Git, frontend settings and shell history. If Brevo tracking is enabled for the account, review the transactional tracking settings before testing. The application email contains plain text and HTML without external assets or tracking links.
3. Run the API against a fresh disposable SQLite file. The commands use the existing clean Python runtime. If the runtime lives elsewhere, set `$otpPython` to its Python executable.

```powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\backend'
$otpPython = 'D:\ImpactTrace-AI\backend\.venv-clean\Scripts\python.exe'
$env:APP_ENV = 'development'
$env:REGISTRATION_MODE = 'open'
$env:EMAIL_VERIFICATION = 'required'
$env:DATABASE_URL = 'sqlite:///./otp-acceptance.db'
$env:DIRECT_DATABASE_URL = ''
$env:ENABLE_AI = 'false'
$env:EMAIL_PROVIDER = 'brevo'
$env:EMAIL_SENDER_ADDRESS = Read-Host 'Brevo-verified sender address'
$env:EMAIL_SENDER_NAME = 'ImpactTrace AI'
$env:EMAIL_PROVIDER_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Brevo API key' -AsSecureString)).Password
$env:OTP_DIGEST_SECRET = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).TrimEnd('=').Replace('+','-').Replace('/','_')
& $otpPython -m alembic upgrade head
& $otpPython -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\frontend'
$env:VITE_REGISTRATION_MODE = 'open'
npm.cmd run dev
```

Open [the local app](http://127.0.0.1:5173/register). Submit an approved address, check the actual inbox, enter the six-digit code and sign in. Confirm a protected workspace is accessible only after normal sign-in, and repeat with an expired code or a resend. Record the time and actual inbox delivery result without capturing the code or credentials. Close the API terminal after the check. HTTP 201 from Brevo means accepted by the provider. Inbox receipt needs separate confirmation. The automated suite uses mocked delivery.

Brevo offers transactional email over HTTPS. Its published Free allowance was 300 messages per day when reviewed. Its account-level quota can be shared with other sends, and excess transactional messages may be queued. Check sender and Free limits before enabling real traffic. A queued email can arrive after the code expires. Production signup remains closed pending separate authorization and hosted verification. Render Free blocks common outbound SMTP ports, so use Brevo's HTTPS API.

[Brevo transactional endpoint](https://developers.brevo.com/reference/send-transac-email) · [Brevo Free plan](https://help.brevo.com/hc/en-us/articles/208580669-FAQs-What-are-the-limits-of-the-Free-plan) · [Brevo sender setup](https://help.brevo.com/hc/en-us/articles/208836149-Create-a-new-sender-From-name-and-From-email) · [Render Free limits](https://render.com/articles/can-i-send-email-over-smtp-from-render)

## Configuration

| Variable | Contract |
| --- | --- |
| `REGISTRATION_MODE` and `VITE_REGISTRATION_MODE` | Set both to `disabled` in production for the restricted release. Trusted provisioning and existing logins remain available. |
| `EMAIL_VERIFICATION` | `required` by default. `local-off` is available for the offline development harness and rejected in production. |
| `EMAIL_PROVIDER` | `brevo` when enabling real registration email. |
| `EMAIL_PROVIDER_API_KEY`, `EMAIL_SENDER_ADDRESS`, `EMAIL_SENDER_NAME` | Server-side API key, verified sender, and display name. |
| `OTP_DIGEST_SECRET` | Independent URL-safe random secret from 32 or more random bytes. Accepted syntax is 43 to 128 URL-safe characters. |
| `OTP_TTL_SECONDS`, `OTP_MAX_ATTEMPTS`, `OTP_RESEND_SECONDS`, `OTP_MAX_RESENDS`, `OTP_DAILY_BUDGET` | Safe ranges are 60–300 seconds, 1–5 attempts, 60–300 seconds, 0–3 resends and 1–250 sends per day. Defaults are 300, 5, 60, 3 and 150. |


## Password recovery

The sign-in page links to recovery for active, mailbox-verified developers. Signup can remain closed. Legacy accounts retain password sign-in and require operator assistance for recovery. Disabled, demo and administrative accounts are ineligible for self-service recovery.

Recovery uses the existing six-tile OTP, five-minute default code expiry, 15-minute flow, and shared persistent delivery budget. Real and shadow challenges have the same public response and retry behavior. The API schedules provider delivery after sending the response. The five-minute reset grant stays in the browser's in-memory component state. The server stores its purpose-separated digest. A completed reset consumes the grant, replaces the password hash and deletes the account's sessions in one transaction. Notification delivery is best effort and uses the same application-wide budget.

### Live recovery acceptance

Run from an interactive PowerShell window. The harness uses an isolated, disposable SQLite database with signup disabled and the authorized mailbox. It checks revoked access, revoked refresh, rejection of the old password and sign-in with the new one. It prompts for the recovery code and confirmation of the separate password-change notification.

```powershell
Set-Location 'D:\workspace\ImpactTrace-candidate-e5a29473\backend'
$recoveryPython = 'D:\ImpactTrace-AI\backend\.venv-clean\Scripts\python.exe'
$recipient = Read-Host 'Authorized test mailbox'
$env:EMAIL_PROVIDER = 'brevo'
$env:EMAIL_SENDER_ADDRESS = Read-Host 'Verified Brevo sender'
$env:EMAIL_PROVIDER_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Brevo API key' -AsSecureString)).Password
$env:OTP_DIGEST_SECRET = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).TrimEnd('=').Replace('+','-').Replace('/','_')
try {
    & $recoveryPython -m scripts.verify_recovery_delivery --email $recipient
} finally {
    Remove-Item Env:EMAIL_PROVIDER_API_KEY,Env:OTP_DIGEST_SECRET -ErrorAction SilentlyContinue
}
```

[OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
