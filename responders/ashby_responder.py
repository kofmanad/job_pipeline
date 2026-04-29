"""
ashby_responder — submits application via Ashby job board API.
POST https://api.ashbyhq.com/posting-api/application/create
"""
import re
import sys
import json
import base64
import datetime as dt
import urllib.request
from pathlib import Path
from .base import Responder, Result

_ASHBY_RE = re.compile(r'ashbyhq\.com/([^/]+)/([^/?#]+)', re.I)


class AshbyResponder(Responder):
    name = 'ashby'

    def can_handle(self, job: dict) -> bool:
        return bool(_ASHBY_RE.search(job.get('url', '')))

    def submit(self, job: dict, profile: dict, dry_run: bool = False) -> Result:
        now = dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
        url = job.get('url', '')
        m = _ASHBY_RE.search(url)
        if not m:
            return Result(status='skipped', channel='ashby', message='no ashby job id', submitted_at=now)

        org_slug, job_posting_id = m.group(1), m.group(2)
        apply_url = 'https://api.ashbyhq.com/posting-api/application/create'

        candidate_name = profile.get('candidate_name', '')
        career_email = profile.get('_career_email', '')
        phone = profile.get('phone', '')
        cover = job.get('cover_letter', '')
        lang = 'ru' if job.get('russian_language', True) else 'en'
        work_dir = Path(__file__).parent.parent
        resume_path = work_dir / profile.get(f'resume_{lang}', f'profile/resume_{lang}.pdf')

        if dry_run:
            print(
                f'[dry-run][ashby] Would POST {apply_url} '
                f'org={org_slug!r} job={job_posting_id!r} '
                f'email={career_email!r} resume={"ok" if resume_path.exists() else "MISSING"}',
                file=sys.stderr,
            )
            return Result(status='sent', channel='ashby', message=f'dry-run → {apply_url}', submitted_at=now)

        if not career_email:
            return Result(status='failed', channel='ashby', message='CAREER_EMAIL not set', submitted_at=now)
        if not resume_path.exists():
            return Result(status='failed', channel='ashby',
                          message=f'resume not found: {resume_path}', submitted_at=now)

        first, last = (candidate_name.split(' ', 1) + [''])[:2]
        pdf_b64 = base64.b64encode(resume_path.read_bytes()).decode('ascii')

        payload = {
            'jobPostingId': job_posting_id,
            'organizationId': org_slug,
            'applicationForm': {
                '_systemfield_name': candidate_name,
                '_systemfield_email': career_email,
                '_systemfield_phone': phone,
                '_systemfield_resume_cv': {
                    'fileName': resume_path.name,
                    'content': pdf_b64,
                    'mediaType': 'application/pdf',
                },
                '_systemfield_cover_letter': cover,
            },
        }

        req = urllib.request.Request(
            apply_url,
            data=json.dumps(payload).encode('utf-8'),
            headers={
                'Content-Type': 'application/json',
                'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64)',
            },
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                code = resp.status
                body = json.loads(resp.read().decode('utf-8'))
            if code in (200, 201) and body.get('success'):
                return Result(status='sent', channel='ashby',
                              message=f'HTTP {code}', submitted_at=now, artifact_url=url)
            return Result(status='failed', channel='ashby',
                          message=f'HTTP {code}: {str(body)[:200]}', submitted_at=now)
        except Exception as exc:
            print(f'[ashby] submit error: {exc}', file=sys.stderr)
            return Result(status='failed', channel='ashby', message=str(exc), submitted_at=now)
