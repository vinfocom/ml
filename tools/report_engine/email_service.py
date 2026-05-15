import os
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()

SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT_RAW = os.getenv("SMTP_PORT")
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASS = os.getenv("SMTP_PASS")
BASE_URL = os.getenv("BASE_URL")  # VERY IMPORTANT

def _parse_smtp_port(value):
    if value is None:
        return None
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


SMTP_PORT = _parse_smtp_port(SMTP_PORT_RAW)


def send_report_ready_email(
    to_email: str,
    user_name: str,
    project_name: str,
    report_id: str,
    download_url: str | None = None,
):
    if not SMTP_HOST or not SMTP_PORT or not SMTP_USER or not SMTP_PASS:
        # Keep report generation alive even when SMTP env vars are missing
        print("[Email] SMTP not fully configured; skipping email send.")
        return

    if not download_url:
        base = (BASE_URL or "").rstrip("/")
        download_url = f"{base}/api/report/download/{report_id}"

    msg = EmailMessage()
    msg["From"] = SMTP_USER
    msg["To"] = to_email
    msg["Subject"] = f"Drive Test Report Ready – {project_name}"

    msg.set_content(
        f"""Hello {user_name},

Your drive test report for {project_name} has been generated successfully.

You can download the report using the link below:
{download_url}

Regards,
Network Analytics Team
"""
    )

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.login(SMTP_USER, SMTP_PASS)
        server.send_message(msg)
