"""
greenhouse_responder — submits application via Greenhouse job board API.
Uses the public Apply API: POST https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs/{job_id}/applications
"""
import re
import sys
import json
import datetime as dt
import urllib.request
from pathlib import Path
from .base import Responder, Result

_GH_RE = re.compile(r'boards\.greenhouse\.io/([^/]+)/jobs/(\d+)', re.I)


def _encode_multipart(fields: dict, files: dict, boundary: str) -> bytes:
    parts = []
    for name, value in fields.items():
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        )
    for name, (filename, data) in files.items():
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\nContent-Type: application/pdf\r\n\r\n'.encode()
            + data + b'\r\n'
        )
    parts.append(f'--{boundary}--\r\n'.encode())
    return b''.join(parts)


class GreenhouseResponder(Responder):
    name = 'greenhouse'

    def can_handle(self, job: dict) -> bool:
        return bool(_GH_RE.search(job.get('url', '')))

    def submit(self, job: dict, profile: dict, dry_run: bool = False) -> Result:
        now = dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
        url = job.get('url', '')
        m = _GH_RE.search(url)
        if not m:
            return Result(status='skipped', channel='greenhouse', message='no GH board/job id', submitted_at=now)

        board_token, job_id = m.group(1), m.group(2)
        apply_url = f'https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs/{job_id}/applications'

        candidate_name = profile.get('candidate_name', '')
        career_email = profile.get('_career_email', '')
        phone = profile.get('phone', '')
        cover = job.get('cover_letter', '')
        lang = 'ru' if job.get('russian_language', True) else 'en'
        work_dir = Path(__file__).parent.parent
        resume_path = work_dir / profile.get(f'resume_{lang}', f'profile/resume_{lang}.pdf')

        if dry_run:
            print(
                f'[dry-run][greenhouse] Would POST {apply_url} '
                f'name={candidate_name!r} email={career_email!r}'
                f' resume={"ok" if resume_path.exists() else "MISSING"}',
                file=sys.stderr,
            )
            return Result(status='sent', channel='greenhouse', message=f'dry-run → {apply_url}', submitted_at=now)

        if not career_email:
            return Result(status='failed', channel='greenhouse', message='CAREER_EMAIL not set', submitted_at=now)
        if not resume_path.exists():
            return Result(status='failed', channel='greenhouse',
                          message=f'resume not found: {resume_path}', submitted_at=now)

        boundary = 'GHBoundary' + dt.datetime.utcnow().strftime('%H%M%S%f')
        first, last = (candidate_name.split(' ', 1) + [''])[:2]
        body = _encode_multipart(
            fields={
                'first_name': first,
                'last_name': last or first,
                'email': career_email,
                'phone': phone,
                'cover_letter': cover,
            },
            files={'resume': (resume_path.name, resume_path.read_bytes())},
            boundary=boundary,
        )

        req = urllib.request.Request(
            apply_url,
            data=body,
            headers={
                'Content-Type': f'multipart/form-data; boundary={boundary}',
                'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64)',
            },
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                code = resp.status
            if code in (200, 201):
                return Result(status='sent', channel='greenhouse',
                              message=f'HTTP {code}', submitted_at=now, artifact_url=url)
            return Result(status='failed', channel='greenhouse',
                          message=f'HTTP {code}', submitted_at=now)
        except Exception as exc:
            print(f'[greenhouse] submit error: {exc}', file=sys.stderr)
            return Result(status='failed', channel='greenhouse', message=str(exc), submitted_at=now)
