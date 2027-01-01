"""Transactional email sending via Resend's REST API."""

import html
import logging
from urllib.parse import urlencode

import httpx

from app.core.settings import get_settings

logger = logging.getLogger(__name__)
RESEND_EMAILS_URL = "https://api.resend.com/emails"


def build_verification_url(token: str) -> str:
    settings = get_settings()
    base = settings.frontend_origin.rstrip("/")
    query = urlencode({"token": token})
    return f"{base}/verify-email?{query}"


def _send_resend_email(
    *,
    recipient_email: str,
    subject: str,
    html_body: str,
    text_body: str,
    purpose: str,
) -> None:
    settings = get_settings()
    api_key = settings.resend_api_key.strip()
    if not api_key:
        raise RuntimeError(
            "RESEND_API_KEY is not configured. Add it to backend/.env and restart the backend."
        )

    from_email = settings.resend_from_email.strip() or "The Sweep <onboarding@resend.dev>"
    payload = {
        "from": from_email,
        "to": [recipient_email],
        "subject": subject,
        "html": html_body,
        "text": text_body,
    }

    try:
        with httpx.Client(timeout=20) as client:
            response = client.post(
                RESEND_EMAILS_URL,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        logger.warning(
            "Resend rejected %s email (status=%s body=%s)",
            purpose,
            exc.response.status_code,
            exc.response.text[:300],
        )
        raise RuntimeError(
            f"Could not send {purpose} email (Resend HTTP {exc.response.status_code})."
        ) from exc
    except httpx.HTTPError as exc:
        logger.warning("Resend network error while sending %s email: %s", purpose, exc)
        raise RuntimeError(f"Could not reach Resend to send the {purpose} email.") from exc


def send_verification_email(recipient_email: str, raw_token: str) -> None:
    """Send an account verification link email using Resend."""
    settings = get_settings()
    verify_url = build_verification_url(raw_token)
    escaped_url = html.escape(verify_url, quote=True)
    escaped_email = html.escape(recipient_email)
    hours = settings.email_verification_expire_hours

    text_body = (
        f"Welcome to The Sweep!\n\n"
        f"Please verify your email address ({recipient_email}) to activate your account:\n"
        f"{verify_url}\n\n"
        f"This link expires in {hours} hours.\n\n"
        f"If you did not create an account, you can safely ignore this email."
    )

    html_body = f"""<!doctype html>
<html lang="en">
  <body style="margin:0;padding:32px 16px;background:#f4f8f5;font-family:Arial,Helvetica,sans-serif;color:#202922;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:520px;margin:0 auto;background:#ffffff;border:1px solid #e2e9e3;border-radius:16px;overflow:hidden;">
      <tr>
        <td style="padding:32px 32px 24px;">
          <div style="font-size:21px;font-weight:800;letter-spacing:-0.5px;color:#173b35;margin-bottom:24px;">
            The Sweep<span style="color:#d38763;">.</span>
          </div>
          <h1 style="margin:0 0 12px;font-size:22px;line-height:1.3;color:#1f2d24;">
            Verify your email address
          </h1>
          <p style="margin:0 0 22px;font-size:14px;line-height:1.6;color:#556358;">
            Thanks for creating an account with <strong>{escaped_email}</strong>. Click the button below to verify your email and start using your workspace.
          </p>
          <a href="{escaped_url}" style="display:inline-block;padding:13px 22px;border-radius:9px;background:#2d694f;color:#ffffff;font-size:14px;font-weight:700;text-decoration:none;">
            Verify email address
          </a>
          <p style="margin:24px 0 6px;font-size:12px;line-height:1.5;color:#748177;">
            Or copy and paste this link into your browser:
          </p>
          <p style="margin:0;font-size:12px;line-height:1.5;word-break:break-all;color:#2d694f;">
            <a href="{escaped_url}" style="color:#2d694f;text-decoration:underline;">{escaped_url}</a>
          </p>
        </td>
      </tr>
      <tr>
        <td style="padding:16px 32px;background:#f7faf7;border-top:1px solid #e8eee8;font-size:12px;line-height:1.5;color:#7a877d;">
          This link expires in {hours} hours. If you didn&rsquo;t sign up for The Sweep, you can safely ignore this email.
        </td>
      </tr>
    </table>
  </body>
</html>"""

    _send_resend_email(
        recipient_email=recipient_email,
        subject="Verify your email for The Sweep",
        html_body=html_body,
        text_body=text_body,
        purpose="verification",
    )


def send_password_reset_otp_email(recipient_email: str, otp: str) -> None:
    """Send a 6-digit password reset OTP email using Resend."""
    settings = get_settings()
    minutes = settings.password_reset_otp_expire_minutes
    escaped_email = html.escape(recipient_email)
    escaped_otp = html.escape(otp)
    reset_url = f"{settings.frontend_origin.rstrip('/')}/forgot-password"
    escaped_reset_url = html.escape(reset_url, quote=True)

    text_body = (
        f"The Sweep — Password Reset Code\n\n"
        f"We received a request to reset the password for {recipient_email}.\n\n"
        f"Your 6-digit verification code is: {otp}\n\n"
        f"Enter this code on the password reset page:\n{reset_url}\n\n"
        f"This code expires in {minutes} minutes.\n\n"
        f"If you did not request a password reset, you can safely ignore this email. Your password will remain unchanged."
    )

    html_body = f"""<!doctype html>
<html lang="en">
  <body style="margin:0;padding:32px 16px;background:#f4f8f5;font-family:Arial,Helvetica,sans-serif;color:#202922;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:520px;margin:0 auto;background:#ffffff;border:1px solid #e2e9e3;border-radius:16px;overflow:hidden;">
      <tr>
        <td style="padding:32px 32px 24px;">
          <div style="font-size:21px;font-weight:800;letter-spacing:-0.5px;color:#173b35;margin-bottom:24px;">
            The Sweep<span style="color:#d38763;">.</span>
          </div>
          <h1 style="margin:0 0 12px;font-size:22px;line-height:1.3;color:#1f2d24;">
            Reset your password
          </h1>
          <p style="margin:0 0 22px;font-size:14px;line-height:1.6;color:#556358;">
            Use the 6-digit code below to reset the password for <strong>{escaped_email}</strong>.
          </p>
          <div style="margin:0 0 22px;padding:18px 20px;border-radius:12px;background:#f1f7f2;border:1px solid #d2e3d5;text-align:center;">
            <span style="font-family:'Courier New',Courier,monospace;font-size:32px;font-weight:700;letter-spacing:10px;color:#173b35;">
              {escaped_otp}
            </span>
          </div>
          <p style="margin:0 0 8px;font-size:13px;line-height:1.5;color:#556358;">
            This code expires in <strong>{minutes} minutes</strong> and can only be used once.
          </p>
          <p style="margin:0;font-size:12px;line-height:1.5;color:#748177;">
            Return to <a href="{escaped_reset_url}" style="color:#2d694f;text-decoration:underline;">{escaped_reset_url}</a> to enter your code.
          </p>
        </td>
      </tr>
      <tr>
        <td style="padding:16px 32px;background:#f7faf7;border-top:1px solid #e8eee8;font-size:12px;line-height:1.5;color:#7a877d;">
          If you didn&rsquo;t request a password reset, you can safely ignore this email. Your password won&rsquo;t change.
        </td>
      </tr>
    </table>
  </body>
</html>"""

    _send_resend_email(
        recipient_email=recipient_email,
        subject="Your password reset code for The Sweep",
        html_body=html_body,
        text_body=text_body,
        purpose="password reset",
    )
