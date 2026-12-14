"""Send a verification message through the fixed Brevo HTTPS endpoint."""
import httpx

from .. import config


def verification_message(code: str, ttl: int) -> tuple[str, str]:
    minutes = (ttl + 59) // 60
    expiry = f"Expires within {minutes} minute{'s' if minutes != 1 else ''}."
    purpose = "Use this six-digit code to verify the email address for your ImpactTrace AI account."
    advice = "If you did not request registration, ignore this email. Never share this code."
    plain = f"ImpactTrace AI\n\n{purpose}\n\n{code}\n\n{expiry}\n\n{advice}"
    html = (
        '<html><body style="margin:0;padding:28px;background:#f4f1ed;color:#242426;font:16px system-ui,sans-serif">'
        '<main style="max-width:520px;margin:auto;background:#fff;padding:28px;border-radius:16px">'
        '<p style="font-weight:bold;color:#125966">ImpactTrace AI</p><h1>Verify your email</h1>'
        f'<p>{purpose}</p><p style="font-size:30px;font-weight:bold;letter-spacing:0.2em">{code}</p>'
        f'<p>{expiry}</p><p>{advice}</p></main></body></html>'
    )
    return plain, html


def send_verification(recipient: str, code: str, ttl: int) -> bool:
    plain, html = verification_message(code, ttl)
    try:
        with httpx.Client(timeout=httpx.Timeout(6, connect=3), follow_redirects=False, trust_env=False) as client:
            with client.stream("POST", "https://api.brevo.com/v3/smtp/email",
                               headers={"api-key": config.EMAIL_PROVIDER_API_KEY, "Accept": "application/json"},
                               json={"sender": {"email": config.EMAIL_SENDER_ADDRESS, "name": config.EMAIL_SENDER_NAME},
                                     "to": [{"email": recipient}], "subject": "Verify your ImpactTrace AI email",
                                     "textContent": plain, "htmlContent": html}) as response:
                return response.status_code == 201
    except httpx.HTTPError:
        return False
