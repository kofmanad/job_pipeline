"""
telegram_responder — sends a DM to a recruiter via Telethon (existing session).
Activated when job source is 'telegram' and a @username contact can be extracted.
"""
import re
import sys
import datetime as dt
from pathlib import Path
from .base import Responder, Result

_AT_RE = re.compile(r'@([A-Za-z][A-Za-z0-9_]{4,31})')
_TG_URL_RE = re.compile(r't\.me/([A-Za-z][A-Za-z0-9_]{4,31})')

_DM_MAX_CHARS = 1000


def _extract_contact(job: dict) -> str:
    """Extract @username from job notes or title (set by tg_collector)."""
    haystack = ' '.join([
        job.get('notes', '') or '',
        job.get('title', '') or '',
        job.get('description', '') or '',
    ])
    for m in _AT_RE.finditer(haystack):
        username = m.group(1).lower()
        # Skip well-known channel names stored in query field
        if username in {'qa_jobs', 'qa_vacancies', 'forallqa', 'qa_work', 'remote_jobs_ru', 'itjobs_kz'}:
            continue
        return '@' + m.group(1)
    for m in _TG_URL_RE.finditer(haystack):
        return '@' + m.group(1)
    return ''


class TelegramResponder(Responder):
    name = 'telegram'

    def __init__(self, session_dir: Path, api_id: str, api_hash: str):
        self.session_dir = session_dir
        self.api_id = api_id
        self.api_hash = api_hash

    def can_handle(self, job: dict) -> bool:
        if not (self.api_id and self.api_hash):
            return False
        if job.get('source', '') != 'other' or 't.me/' not in job.get('url', ''):
            return False
        return bool(_extract_contact(job))

    def submit(self, job: dict, profile: dict, dry_run: bool = False) -> Result:
        now = dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
        contact = _extract_contact(job)
        if not contact:
            return Result(status='skipped', channel='telegram',
                          message='no @contact found', submitted_at=now)

        company = job.get('company', '?')
        role = job.get('role', '?')
        cover = job.get('cover_letter', '').strip()

        # Shorter version for DM
        short_cover = cover[:500] + ('…' if len(cover) > 500 else '')
        text = (
            f'Здравствуйте! Увидел вакансию {role} в {company} и хотел бы откликнуться.\n\n'
            f'{short_cover}'
        )[:_DM_MAX_CHARS]

        if dry_run:
            print(f'[dry-run][telegram] Would DM {contact}: {text[:80]}…', file=sys.stderr)
            return Result(status='sent', channel='telegram',
                          message=f'dry-run → {contact}', submitted_at=now)

        try:
            import asyncio
            from telethon import TelegramClient

            async def _send():
                session_path = str(self.session_dir / 'auto_responder')
                async with TelegramClient(session_path, int(self.api_id), self.api_hash) as client:
                    await client.send_message(contact, text)

            asyncio.run(_send())
            return Result(status='sent', channel='telegram',
                          message=f'DM sent to {contact}', submitted_at=now,
                          artifact_url=f'https://t.me/{contact.lstrip("@")}')
        except Exception as exc:
            print(f'[telegram] DM error: {exc}', file=sys.stderr)
            return Result(status='failed', channel='telegram', message=str(exc), submitted_at=now)
