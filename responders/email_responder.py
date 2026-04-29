"""
email_responder — sends cover letter + resume PDF via SMTP.
Activated when the job page contains an email address.
Requires env: CAREER_EMAIL, CAREER_SMTP_HOST, CAREER_SMTP_PORT, CAREER_SMTP_PASSWORD.
"""
import re
import smtplib
import sys
import datetime as dt
from email.message import EmailMessage
from pathlib import Path
from .base import Responder, Result

_EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}')
_SKIP_DOMAINS = {'example.com', 'sentry.io', 'noreply.com', 'notifications.com'}


def extract_contact_email(text: str) -> str:
    """Find first plausible contact email in job text."""
    for m in _EMAIL_RE.finditer(text or ''):
        addr = m.group(0).lower()
        domain = addr.split('@', 1)[1]
        if domain not in _SKIP_DOMAINS and not domain.startswith('no-reply'):
            return addr
    return ''


class EmailResponder(Responder):
    name = 'email'

    def __init__(self, smtp_host: str, smtp_port: int, sender: str, password: str):
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.sender = sender
        self.password = password

    def can_handle(self, job: dict) -> bool:
        if not (self.smtp_host and self.sender and self.password):
            return False
        # Look for email in stored notes + description fields
        haystack = ' '.join([
            job.get('notes', '') or '',
            job.get('page_excerpt', '') or '',
        ])
        return bool(extract_contact_email(haystack))

    def submit(self, job: dict, profile: dict, dry_run: bool = False) -> Result:
        now = dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')

        haystack = ' '.join([job.get('notes', '') or '', job.get('page_excerpt', '') or ''])
        to_addr = extract_contact_email(haystack)
        if not to_addr:
            return Result(status='skipped', channel='email', message='no contact email found', submitted_at=now)

        company = job.get('company', '?')
        role = job.get('role', '?')
        cover = job.get('cover_letter', '').strip()
        candidate_name = profile.get('candidate_name', '')

        subject = f'Отклик на вакансию {role} — {candidate_name}'.strip()
        body = f'{cover}\n\n--\n{candidate_name}'

        # Find resume PDF
        work_dir = Path(__file__).parent.parent
        lang = 'ru' if job.get('russian_language', True) else 'en'
        resume_path = work_dir / profile.get(f'resume_{lang}', f'profile/resume_{lang}.pdf')
        if not resume_path.exists():
            resume_path = work_dir / profile.get('resume_ru', 'profile/resume_ru.pdf')

        if dry_run:
            has_resume = resume_path.exists()
            print(
                f'[dry-run][email] Would send to {to_addr}: "{subject}"'
                f' (resume: {"found" if has_resume else "MISSING"})',
                file=sys.stderr,
            )
            return Result(status='sent', channel='email', message=f'dry-run → {to_addr}', submitted_at=now)

        msg = EmailMessage()
        msg['Subject'] = subject
        msg['From'] = self.sender
        msg['To'] = to_addr
        msg.set_content(body)

        if resume_path.exists():
            pdf_bytes = resume_path.read_bytes()
            msg.add_attachment(pdf_bytes, maintype='application', subtype='pdf',
                               filename=resume_path.name)

        try:
            with smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, timeout=30) as s:
                s.login(self.sender, self.password)
                s.send_message(msg)
            return Result(status='sent', channel='email',
                          message=f'sent to {to_addr}', submitted_at=now,
                          artifact_url=f'mailto:{to_addr}')
        except Exception as exc:
            print(f'[email] send failed: {exc}', file=sys.stderr)
            return Result(status='failed', channel='email', message=str(exc), submitted_at=now)
