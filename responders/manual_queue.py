"""
manual_queue — fallback responder for LinkedIn, Wellfound, hh.ru (pre-OAuth), career.habr, djinni.
Sends a Telegram card to the user with the cover letter and a direct Apply link.
The user applies manually and then marks Applied? = true in Notion.
"""
import subprocess
import sys
from .base import Responder, Result


TELEGRAM_MAX_CHARS = 4000


def _send_telegram(text: str, chat_id: str) -> bool:
    try:
        res = subprocess.run(
            ['openclaw', 'message', 'send',
             '--channel', 'telegram',
             '--target', chat_id,
             '--message', text],
            capture_output=True, text=True, timeout=20,
        )
        return res.returncode == 0
    except Exception as exc:
        print(f'[manual_queue] TG error: {exc}', file=sys.stderr)
        return False


class ManualQueueResponder(Responder):
    name = 'manual'

    def __init__(self, chat_id: str):
        self.chat_id = chat_id

    def can_handle(self, job: dict) -> bool:
        return True  # always last-resort fallback

    def submit(self, job: dict, profile: dict, dry_run: bool = False) -> Result:
        import datetime as dt
        now = dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')

        company = job.get('company', '?')
        role = job.get('role', '?')
        score = job.get('match_score', 0)
        url = job.get('url', '')
        cover = job.get('cover_letter', '').strip()

        lines = [
            f'👔 Новая вакансия для ручного отклика',
            f'',
            f'🏢 {company}',
            f'💼 {role}',
            f'⭐ Score: {score}',
            f'',
            f'📝 Сопроводительное:',
            cover[:800] + ('…' if len(cover) > 800 else ''),
            f'',
            f'🔗 Apply: {url}',
            f'',
            f'✅ После отклика — поставь Applied? = true в Notion.',
        ]
        text = '\n'.join(lines)[:TELEGRAM_MAX_CHARS]

        if dry_run:
            print(f'[dry-run][manual] Would send TG card: {company} — {role}', file=sys.stderr)
            return Result(status='needs_human', channel='manual', message='dry-run', submitted_at=now)

        ok = _send_telegram(text, self.chat_id)
        if ok:
            return Result(status='needs_human', channel='manual',
                          message='TG card sent', submitted_at=now)
        return Result(status='failed', channel='manual',
                      message='TG send failed', submitted_at=now)
