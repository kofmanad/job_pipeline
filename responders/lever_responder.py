"""
lever_responder — submits application to jobs.lever.co via their public form endpoint.
POST https://jobs.lever.co/{company}/{job-id}/apply (multipart/form-data)
"""
import re
import sys
import datetime as dt
import urllib.request
import urllib.parse
from pathlib import Path
from .base import Responder, Result

_LEVER_RE = re.compile(r'jobs\.lever\.co/([^/]+)/([0-9a-f\-]{36})', re.I)


class LeverResponder(Responder):
    name = 'lever'

    def can_handle(self, job: dict) -> bool:
        return bool(_LEVER_RE.search(job.get('url', '')))

    def submit(self, job: dict, profile: dict, dry_run: bool = False) -> Result:
        now = dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
        url = job.get('url', '')
        m = _LEVER_RE.search(url)
        if not m:
            return Result(status='skipped', channel='lever', message='no lever job ID', submitted_at=now)

        company_slug, job_id = m.group(1), m.group(2)
        apply_url = f'https://jobs.lever.co/{company_slug}/{job_id}/apply'

        candidate_name = profile.get('candidate_name', '')
        career_email = profile.get('_career_email', '')  # resolved at runtime by auto_responder
        phone = profile.get('phone', '')
        cover = job.get('cover_letter', '')
        lang = 'ru' if job.get('russian_language', True) else 'en'
        work_dir = Path(__file__).parent.parent
        resume_path = work_dir / profile.get(f'resume_{lang}', f'profile/resume_{lang}.pdf')

        if dry_run:
            has_resume = resume_path.exists()
            print(
                f'[dry-run][lever] Would POST {apply_url} '
                f'name={candidate_name!r} email={career_email!r}'
                f' resume={"ok" if has_resume else "MISSING"}',
                file=sys.stderr,
            )
            return Result(status='sent', channel='lever', message=f'dry-run → {apply_url}', submitted_at=now)

        if not career_email:
            return Result(status='failed', channel='lever', message='CAREER_EMAIL not set', submitted_at=now)
        if not resume_path.exists():
            return Result(status='failed', channel='lever',
                          message=f'resume not found: {resume_path}', submitted_at=now)

        # Build multipart form (lever uses standard HTML form fields)
        import io
        boundary = '----WebKitFormBoundary' + dt.datetime.utcnow().strftime('%H%M%S%f')

        def part_text(name: str, value: str) -> bytes:
            return (
                f'--{boundary}\r\n'
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
                f'{value}\r\n'
            ).encode('utf-8')

        def part_file(name: str, filename: str, data: bytes) -> bytes:
            header = (
                f'--{boundary}\r\n'
                f'Content-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
                f'Content-Type: application/pdf\r\n\r\n'
            ).encode('utf-8')
            return header + data + b'\r\n'

        parts = [
            part_text('name', candidate_name),
            part_text('email', career_email),
            part_text('phone', phone),
            part_text('comments', cover),
            part_file('resume', resume_path.name, resume_path.read_bytes()),
        ]
        body = b''.join(parts) + f'--{boundary}--\r\n'.encode('utf-8')

        req = urllib.request.Request(
            apply_url,
            data=body,
            headers={
                'Content-Type': f'multipart/form-data; boundary={boundary}',
                'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64)',
                'Referer': url,
            },
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                status_code = resp.status
            if status_code in (200, 201, 302):
                return Result(status='sent', channel='lever',
                              message=f'HTTP {status_code}', submitted_at=now, artifact_url=apply_url)
            return Result(status='failed', channel='lever',
                          message=f'HTTP {status_code}', submitted_at=now)
        except Exception as exc:
            print(f'[lever] submit error: {exc}', file=sys.stderr)
            return Result(status='failed', channel='lever', message=str(exc), submitted_at=now)
