"""
mailer.py — NEW FILE. Real email delivery for OTP codes and password-reset
links, using Python's built-in smtplib (no paid service required — works
with any SMTP account: Gmail, Outlook, Zoho, or an email mailbox that
comes with your GoDaddy domain).

WHY THIS EXISTS
------------------
Before this, /send-otp and /forgot-password generated a real code/token but
never actually sent it anywhere — it only appeared in the server's console
log. That's fine for local testing, useless for real users. This file adds
the actual sending step.

IMPORTANT — DEPLOYMENT DOES NOT GIVE YOU THIS FOR FREE
----------------------------------------------------------
Hosting your backend somewhere (GoDaddy or otherwise) does not automatically
grant email or SMS sending. You need real credentials for an SMTP account:
  SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM  (see .env.example)

Cheapest path to a working SMTP account today:
  - Gmail: create an "App Password" (Google Account -> Security -> 2-Step
    Verification -> App Passwords) and use smtp.gmail.com:587.
  - GoDaddy: if you buy a domain email through GoDaddy's Workspace Email,
    it comes with its own SMTP server (smtpout.secureserver.net:587) —
    check GoDaddy's "Email & Office" dashboard for the exact settings.
  - Any other provider (Zoho Mail has a free tier with SMTP included).

WHAT ABOUT SMS?
------------------
True SMS delivery requires a PAID gateway account (Twilio, MSG91,
TextLocal, etc.) — there is no free/automatic way to send an SMS from a
Python script, on GoDaddy or anywhere else. Rather than fake this, OTP
codes are sent via EMAIL below (to the account's registered LOGIN_EMAIL),
which works today with zero extra cost beyond an SMTP account. If you
later want real SMS, see the `send_sms_stub()` function at the bottom —
it shows exactly where to plug in a provider's API call.
"""

import os
import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path
from dotenv import dotenv_values

_ENV_PATH = Path(__file__).parent / '.env'
_env = {**dotenv_values(_ENV_PATH), **os.environ}


def _smtp_configured() -> bool:
    return bool(_env.get('SMTP_HOST') and _env.get('SMTP_USER') and _env.get('SMTP_PASSWORD'))


def send_email(to_email: str, subject: str, body_text: str, body_html: str = None) -> bool:
    """
    Sends a real email via SMTP. Returns True on success, False on any
    failure (never raises — callers should treat email failure as
    non-fatal so a slow/misconfigured mail server doesn't 500 the whole
    request; the OTP/token still exists in the DB either way).
    """
    if not _smtp_configured():
        print(f"[MAILER] SMTP not configured — skipping real send. "
              f"Would have emailed '{subject}' to {to_email}. "
              f"Set SMTP_HOST/SMTP_USER/SMTP_PASSWORD in backend/.env to enable real sending.")
        return False

    host = _env.get('SMTP_HOST')
    port = int(_env.get('SMTP_PORT', 587))
    user = _env.get('SMTP_USER')
    password = _env.get('SMTP_PASSWORD')
    from_addr = _env.get('SMTP_FROM', user)
    from_name = _env.get('SMTP_FROM_NAME', 'SEHDAAR LLP')

    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['From'] = f"{from_name} <{from_addr}>"
    msg['To'] = to_email
    msg.attach(MIMEText(body_text, 'plain'))
    if body_html:
        msg.attach(MIMEText(body_html, 'html'))

    try:
        context = ssl.create_default_context()
        with smtplib.SMTP(host, port, timeout=10) as server:
            server.starttls(context=context)
            server.login(user, password)
            server.sendmail(from_addr, [to_email], msg.as_string())
        print(f"[MAILER] Sent '{subject}' to {to_email}")
        return True
    except Exception as e:
        # Deliberately caught, not raised — a mail server hiccup shouldn't
        # break the signup/login/reset request itself.
        print(f"[MAILER] Failed to send email to {to_email}: {e}")
        return False


def send_otp_email(to_email: str, otp_code: str) -> bool:
    subject = "Your SEHDAAR LLP verification code"
    text = (
        f"Your one-time verification code is: {otp_code}\n\n"
        f"This code expires in 5 minutes. If you didn't request this, you can ignore this email."
    )
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 480px; margin: auto;">
      <h2 style="color:#0f4c3a;">SEHDAAR LLP</h2>
      <p>Your one-time verification code is:</p>
      <p style="font-size: 32px; font-weight: bold; letter-spacing: 6px; color:#0f4c3a;">{otp_code}</p>
      <p style="color:#666;">This code expires in 5 minutes. If you didn't request this, you can safely ignore this email.</p>
    </div>
    """
    return send_email(to_email, subject, text, html)


def send_password_reset_email(to_email: str, reset_token: str, reset_url_base: str = None) -> bool:
    reset_url_base = reset_url_base or _env.get('FRONTEND_RESET_URL', 'http://localhost:5500/reset-password.html')
    reset_link = f"{reset_url_base}?token={reset_token}"
    subject = "Reset your SEHDAAR LLP password"
    text = (
        f"We received a request to reset your password.\n\n"
        f"Click this link to choose a new password (valid for 30 minutes):\n{reset_link}\n\n"
        f"If you didn't request this, you can ignore this email — your password will not change."
    )
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 480px; margin: auto;">
      <h2 style="color:#0f4c3a;">SEHDAAR LLP</h2>
      <p>We received a request to reset your password.</p>
      <p><a href="{reset_link}" style="background:#0f4c3a;color:#fff;padding:10px 20px;
         text-decoration:none;border-radius:4px;display:inline-block;">Reset Password</a></p>
      <p style="color:#666;">This link is valid for 30 minutes. If you didn't request this,
      you can safely ignore this email — your password will not change.</p>
      <p style="color:#999;font-size:12px;">Link not working? Copy this into your browser:<br>{reset_link}</p>
    </div>
    """
    return send_email(to_email, subject, text, html)


def send_sms_stub(to_phone: str, message: str) -> bool:
    """
    Placeholder for real SMS delivery — NOT wired into any route yet.
    OTP is currently delivered by email instead (see send_otp_email above).

    To enable real SMS, sign up for a provider and fill this in, e.g. with Twilio:

        from twilio.rest import Client
        client = Client(os.getenv('TWILIO_SID'), os.getenv('TWILIO_AUTH_TOKEN'))
        client.messages.create(to=to_phone, from_=os.getenv('TWILIO_FROM_NUMBER'), body=message)

    or MSG91 / TextLocal (India-focused, often cheaper for Indian numbers)
    via their HTTP API with `requests.post(...)`. Either way this requires
    a paid account with that provider — there's no free SMS sending option.
    """
    print(f"[SMS STUB] Would send to {to_phone}: {message} "
          f"(no SMS provider configured — see mailer.py docstring)")
    return False
