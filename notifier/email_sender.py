"""Gmail SMTP digest. Uses an App Password (not the account password)."""
from __future__ import annotations

import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import date

import config
from scrapers.base import JobPosting

log = logging.getLogger(__name__)

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587


def send_digest(top_jobs: list[JobPosting]) -> bool:
    if not config.GMAIL_USER or not config.GMAIL_APP_PASSWORD:
        log.info("Email skipped: GMAIL_USER or GMAIL_APP_PASSWORD not set.")
        return False
    if not top_jobs:
        log.info("Email skipped: no jobs to send.")
        return False

    subject = f"H-1B Job Digest - {date.today().isoformat()} ({len(top_jobs)} top matches)"
    html = _render_html(top_jobs)

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = config.GMAIL_USER
    msg["To"] = config.RECIPIENT_EMAIL
    msg.attach(MIMEText(html, "html"))

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(config.GMAIL_USER, config.GMAIL_APP_PASSWORD)
            server.sendmail(config.GMAIL_USER, [config.RECIPIENT_EMAIL], msg.as_string())
        log.info("Digest sent to %s", config.RECIPIENT_EMAIL)
        return True
    except Exception as e:
        log.error("Email send failed: %s", e)
        return False


def _render_html(jobs: list[JobPosting]) -> str:
    rows = []
    for i, j in enumerate(jobs, 1):
        rows.append(
            f"<tr>"
            f"<td>{i}</td>"
            f"<td><b>{_esc(j.company_name)}</b></td>"
            f"<td>{_esc(j.job_title)}</td>"
            f"<td>{_esc(j.location)}</td>"
            f"<td>{_esc(j.date_posted)}</td>"
            f"<td>{j.relevance_score}</td>"
            f"<td>{_esc(j.sponsorship_mentioned)}</td>"
            f"<td><a href='{_esc(j.apply_url)}'>Apply</a></td>"
            f"</tr>"
        )
    table = "".join(rows)
    return f"""
    <html><body style="font-family: Arial, sans-serif;">
    <h2>H-1B-friendly jobs - top {len(jobs)}</h2>
    <p>Scored for Om's profile (Python/Java, FastAPI, distributed systems, 16mo XP).</p>
    <table border="1" cellpadding="8" cellspacing="0" style="border-collapse: collapse;">
      <thead style="background:#111; color:#fff;">
        <tr><th>#</th><th>Company</th><th>Title</th><th>Location</th>
        <th>Posted</th><th>Score</th><th>Sponsor</th><th>Link</th></tr>
      </thead>
      <tbody>{table}</tbody>
    </table>
    <p style="color:#777;font-size:12px;margin-top:24px;">
      Built by Om Patel - documenting my F-1 OPT job search.
    </p>
    </body></html>
    """


def _esc(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
