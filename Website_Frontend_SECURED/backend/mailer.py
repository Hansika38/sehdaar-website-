"""
mailer.py — SMTP email delivery for OTP codes and password-reset links.

Round 2 security fix: round 1 introduced the OTP/reset-token flows but had
nothing wired up to actually deliver them — codes and tokens only ever
printed to the server console (and, in FLASK_ENV=development, echoed back
in the API response for local testing). This module sends real email.

REQUIRED environment variables (see .env.example):
    SMTP_HOST      e.g. smtp.gmail.com  or  smtpout.secureserver.net (GoDaddy)
    SMTP_PORT      587 for STARTTLS (most providers), 465 for implicit TLS
    SMTP_USER      the mailbox username / address to authenticate as
    SMTP_PASSWORD  an app password, NOT your normal account password
    SMTP_FROM      the "From:" address shown to recipients (often same as SMTP_USER)

Optional:
    FRONTEND_RESET_URL   base URL of the reset-password page, e.g.
                          https://sehdaar.com/reset-password.html
                          The token is appended as ?token=... .
                          Defaults to a relative path if unset.

If SMTP_HOST/SMTP_USER/SMTP_PASSWORD are not all set, sending is skipped
gracefully — the message is logged to the console instead and the caller's
request still succeeds. This means a fresh deploy that hasn't configured
SMTP yet won't crash signups/logins; it just won't email anyone until you
fill in real credentials.

Getting credentials:
  - Gmail: enable 2-Step Verification on the account, then create an
    "App Password" (Google Account -> Security -> App passwords). Use that
    16-character value as SMTP_PASSWORD, NOT the account's normal login
    password (Gmail rejects normal passwords for SMTP since ~2022).
    SMTP_HOST=smtp.gmail.com, SMTP_PORT=587.
  - GoDaddy Workspace Email: SMTP_HOST=smtpout.secureserver.net, SMTP_PORT=587
    (or 465 for implicit TLS), SMTP_USER/SMTP_PASSWORD = the mailbox's own
    login credentials.

NOTE ON SMS: no paid SMS gateway account (Twilio/MSG91/etc.) was available
to wire up during this patch, so OTP codes are delivered by email instead
of text message — this works today at zero extra cost. send_sms_stub()
below shows exactly where to plug in a real SMS provider later if needed;
it is not called anywhere yet.
"""

import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

SMTP_HOST = os.getenv('SMTP_HOST')
SMTP_PORT = int(os.getenv('SMTP_PORT', 587))
SMTP_USER = os.getenv('SMTP_USER')
SMTP_PASSWORD = os.getenv('SMTP_PASSWORD')
SMTP_FROM = os.getenv('SMTP_FROM') or SMTP_USER
FRONTEND_RESET_URL = os.getenv('FRONTEND_RESET_URL', '/reset-password.html')


def _smtp_configured() -> bool:
    return bool(SMTP_HOST and SMTP_USER and SMTP_PASSWORD and SMTP_FROM)


def send_email(to_email: str, subject: str, body_text: str, body_html: str = None) -> bool:
    """Send a single email. Returns True if actually sent, False if skipped
    (not configured) or if sending failed — either way, callers should treat
    this as best-effort and not fail the underlying request because of it."""
    if not to_email:
        return False

    if not _smtp_configured():
        print("\n========================================")
        print(f"[MAILER] SMTP not configured — would have emailed: {to_email}")
        print(f"[MAILER] Subject: {subject}")
        print(f"[MAILER] Body:\n{body_text}")
        print("========================================\n")
        return False

    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = SMTP_FROM
        msg['To'] = to_email
        msg.attach(MIMEText(body_text, 'plain'))
        if body_html:
            msg.attach(MIMEText(body_html, 'html'))

        if SMTP_PORT == 465:
            with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=10) as server:
                server.login(SMTP_USER, SMTP_PASSWORD)
                server.sendmail(SMTP_FROM, [to_email], msg.as_string())
        else:
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as server:
                server.starttls()
                server.login(SMTP_USER, SMTP_PASSWORD)
                server.sendmail(SMTP_FROM, [to_email], msg.as_string())
        return True
    except Exception as e:
        # Best-effort delivery: log the failure server-side, but don't let a
        # mail-provider outage break login/signup/OTP flows.
        print(f"[MAILER] Failed to send email to {to_email}: {e}")
        return False


def send_otp_email(to_email: str, otp_code: str, display_name: str = None) -> bool:
    """Send a 6-digit login OTP code."""
    greeting = f"Hi {display_name}," if display_name else "Hi,"
    subject = "Your SEHDAAR LLP login code"
    body_text = (
        f"{greeting}\n\n"
        f"Your one-time login code is: {otp_code}\n\n"
        f"This code expires in 5 minutes. If you did not request this, "
        f"you can safely ignore this email.\n\n"
        f"— SEHDAAR LLP"
    )
    body_html = (
        f"<p>{greeting}</p>"
        f"<p>Your one-time login code is:</p>"
        f"<p style=\"font-size:24px;font-weight:bold;letter-spacing:4px;\">{otp_code}</p>"
        f"<p>This code expires in 5 minutes. If you did not request this, "
        f"you can safely ignore this email.</p>"
        f"<p>— SEHDAAR LLP</p>"
    )
    return send_email(to_email, subject, body_text, body_html)


def send_password_reset_email(to_email: str, reset_token: str, display_name: str = None) -> bool:
    """Send a password-reset link containing the single-use token."""
    greeting = f"Hi {display_name}," if display_name else "Hi,"
    separator = '&' if '?' in FRONTEND_RESET_URL else '?'
    reset_link = f"{FRONTEND_RESET_URL}{separator}token={reset_token}"
    subject = "Reset your SEHDAAR LLP password"
    body_text = (
        f"{greeting}\n\n"
        f"We received a request to reset your password. Click the link below "
        f"to choose a new one — it's valid for 30 minutes:\n\n"
        f"{reset_link}\n\n"
        f"If you did not request this, you can safely ignore this email; "
        f"your password will not be changed.\n\n"
        f"— SEHDAAR LLP"
    )
    body_html = (
        f"<p>{greeting}</p>"
        f"<p>We received a request to reset your password. Click the link "
        f"below to choose a new one — it's valid for 30 minutes:</p>"
        f"<p><a href=\"{reset_link}\">{reset_link}</a></p>"
        f"<p>If you did not request this, you can safely ignore this email; "
        f"your password will not be changed.</p>"
        f"<p>— SEHDAAR LLP</p>"
    )
    return send_email(to_email, subject, body_text, body_html)


def send_sms_stub(phone: str, message: str) -> bool:
    """
    NOT WIRED UP. Placeholder showing where real SMS delivery would go.

    To add real SMS later (e.g. Twilio or MSG91):
      1. pip install twilio  (or the MSG91 SDK / plain requests call)
      2. Add TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN / TWILIO_FROM_NUMBER
         (or the MSG91 equivalents) to .env
      3. Replace the body of this function with an actual API call, e.g.:

            from twilio.rest import Client
            client = Client(os.getenv('TWILIO_ACCOUNT_SID'), os.getenv('TWILIO_AUTH_TOKEN'))
            client.messages.create(body=message, from_=os.getenv('TWILIO_FROM_NUMBER'), to=f"+91{phone}")

      4. Call this from app.py's send_otp()/forgot_password() alongside (or
         instead of) send_otp_email()/send_password_reset_email().
    """
    print(f"[MAILER] send_sms_stub called for {phone} — SMS is not configured; no message was sent.")
    return False
