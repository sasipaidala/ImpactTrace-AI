"""Send a verification message through the fixed Brevo HTTPS endpoint."""
import httpx

from .. import config


def verification_message(code: str, ttl: int, *, recovery: bool = False) -> tuple[str, str]:
    minutes = (ttl + 59) // 60
    expiry = f"Expires within {minutes} minute{'s' if minutes != 1 else ''}."
    purpose = "Use this six-digit code to verify the email address for your ImpactTrace AI account."
    advice = "If you did not request registration, ignore this email. Never share this code."
    title = "Verify your email"
    if recovery:
        title = "Reset your password"
        purpose = "Use this six-digit code to reset your ImpactTrace AI password."
        advice = "If you did not request a password reset, ignore this email. Never share this code."
    plain = f"ImpactTrace AI\n\n{purpose}\n\n{code}\n\n{expiry}\n\n{advice}"
    html = (
        '<html><body style="margin:0;padding:28px;background:#f4f1ed;color:#242426;font:16px system-ui,sans-serif">'
        '<main style="max-width:520px;margin:auto;background:#fff;padding:28px;border-radius:16px">'
        f'<p style="font-weight:bold;color:#125966">ImpactTrace AI</p><h1>{title}</h1>'
        f'<p>{purpose}</p><p style="font-size:30px;font-weight:bold;letter-spacing:0.2em">{code}</p>'
        f'<p>{expiry}</p><p>{advice}</p></main></body></html>'
    )
    return plain, html


def send_verification(recipient: str, code: str, ttl: int) -> bool:
    plain, html = verification_message(code, ttl)
    return send(recipient, "Verify your ImpactTrace AI email", plain, html)


def send_recovery(recipient: str, code: str, ttl: int) -> bool:
    plain, html = verification_message(code, ttl, recovery=True)
    return send(recipient, "Reset your ImpactTrace AI password", plain, html)


def send_password_changed(recipient: str) -> bool:
    message = "Your ImpactTrace AI password was reset and existing sessions were signed out. " \
              "If you did not make this change, contact your workspace operator."
    return send(recipient, "Your ImpactTrace AI password changed", message, f"<p>{message}</p>")


def send(recipient: str, subject: str, plain: str, html: str) -> bool:
    try:
        with httpx.Client(timeout=httpx.Timeout(6, connect=3), follow_redirects=False, trust_env=False) as client:
            with client.stream("POST", "https://api.brevo.com/v3/smtp/email",
                               headers={"api-key": config.EMAIL_PROVIDER_API_KEY, "Accept": "application/json"},
                               json={"sender": {"email": config.EMAIL_SENDER_ADDRESS, "name": config.EMAIL_SENDER_NAME},
                                     "to": [{"email": recipient}], "subject": subject,
                                     "textContent": plain, "htmlContent": html}) as response:
                return response.status_code == 201
    except httpx.HTTPError:
        return False
