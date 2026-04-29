#!/usr/bin/env python3
"""
auto_responder.py — автоматический отклик на вакансии из Notion.

Читает вакансии с Auto-apply=True и Apply Status=pending, выбирает канал отклика
по URL/источнику и отправляет (или показывает план при --dry-run).

Запуск:
  python3 auto_responder.py --dry-run
  python3 auto_responder.py --min-score 70 --limit 10
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import subprocess
import urllib.request
import urllib.parse
from pathlib import Path

WORK_DIR = Path(__file__).resolve().parent
ROOT = WORK_DIR.parent.parent if WORK_DIR.parent.parent.exists() else WORK_DIR
ENV_CANDIDATES = [
    Path(os.getenv('JOB_PIPELINE_ENV_FILE', '')).expanduser() if os.getenv('JOB_PIPELINE_ENV_FILE') else None,
    WORK_DIR / '.env',
    ROOT / '.env',
    Path.cwd() / '.env',
]
RUNS_DIR = WORK_DIR / 'runs'
RUNS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_NOTION_DATA_SOURCE_ID = 'a880201f-500c-834c-8ef4-878f887c2296'
DEFAULT_NOTION_DATABASE_ID = 'c820201f-500c-835b-8eb1-810efef94718'
NOTION_VERSION = '2025-09-03'
TELEGRAM_CHAT_ID = os.getenv('JOB_PIPELINE_TELEGRAM_CHAT_ID', '178595099')


# ---------------------------------------------------------------------------
# Shared utilities (intentionally self-contained, no import from vacancy_pipeline)
# ---------------------------------------------------------------------------

def load_env(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding='utf-8').splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        os.environ.setdefault(key.strip(), value.strip())


def env(name: str, default: str = '') -> str:
    return os.environ.get(name, default)


def log(msg: str) -> None:
    print(msg, file=sys.stderr)


def now_iso() -> str:
    return dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')


def truncate(s: str, n: int) -> str:
    return s if len(s) <= n else s[:n - 1] + '…'


def canonicalize_url(url: str) -> str:
    try:
        p = urllib.parse.urlparse(url)
        qs = urllib.parse.parse_qs(p.query, keep_blank_values=False)
        for key in ('utm_source', 'utm_medium', 'utm_campaign', 'utm_content',
                    'utm_term', 'fbclid', 'gclid', 'ref', 'source'):
            qs.pop(key, None)
        new_query = urllib.parse.urlencode(sorted(qs.items()), doseq=True)
        return urllib.parse.urlunparse(p._replace(query=new_query, fragment=''))
    except Exception:
        return url


# ---------------------------------------------------------------------------
# Notion client
# ---------------------------------------------------------------------------

class NotionClient:
    def __init__(self, api_key: str, data_source_id: str, database_id: str):
        self.api_key = api_key
        self.data_source_id = data_source_id
        self.database_id = database_id

    def _request(self, method: str, path: str, payload=None):
        url = f'https://api.notion.com/v1/{path}'
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Notion-Version': NOTION_VERSION,
            'Content-Type': 'application/json',
        }
        data = None if payload is None else json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.loads(response.read().decode('utf-8'))

    def query_all_pages(self) -> list:
        pages = []
        cursor = None
        while True:
            payload = {'page_size': 100}
            if cursor:
                payload['start_cursor'] = cursor
            data = self._request('POST', f'data_sources/{self.data_source_id}/query', payload)
            pages.extend(data.get('results', []))
            if not data.get('has_more'):
                break
            cursor = data.get('next_cursor')
        return pages

    def update_page(self, page_id: str, properties: dict) -> dict:
        return self._request('PATCH', f'pages/{page_id}', {'properties': properties})


def _get_prop_text(props: dict, name: str) -> str:
    p = props.get(name, {}) or {}
    items = p.get('rich_text') or p.get('title') or []
    return ''.join(i.get('plain_text', '') for i in items)


def _get_prop_select(props: dict, name: str) -> str:
    sel = (props.get(name, {}) or {}).get('select') or {}
    return sel.get('name', '')


def _get_prop_number(props: dict, name: str) -> float:
    return (props.get(name, {}) or {}).get('number') or 0


def _get_prop_checkbox(props: dict, name: str) -> bool:
    return bool((props.get(name, {}) or {}).get('checkbox', False))


def _get_prop_url(props: dict, name: str) -> str:
    return (props.get(name, {}) or {}).get('url') or ''


def _get_prop_date(props: dict, name: str) -> str:
    d = (props.get(name, {}) or {}).get('date') or {}
    return d.get('start', '')


def page_to_job(page: dict) -> dict:
    """Extract a flat job dict from a Notion page object."""
    props = page.get('properties', {})
    return {
        'notion_page_id': page['id'],
        'company': _get_prop_text(props, 'Company'),
        'role': _get_prop_text(props, 'Role'),
        'url': _get_prop_url(props, 'URL'),
        'source': _get_prop_select(props, 'Source'),
        'match_score': int(_get_prop_number(props, 'Match Score')),
        'fit': _get_prop_select(props, 'Fit'),
        'cover_letter': _get_prop_text(props, 'Cover Letter'),
        'notes': _get_prop_text(props, 'Notes'),
        'location': _get_prop_text(props, 'Location'),
        'remote': _get_prop_checkbox(props, 'Remote'),
        'russian_language': _get_prop_checkbox(props, 'Russian Language'),
        'date_found': _get_prop_date(props, 'Date Found'),
        # auto-apply fields (may be absent if not yet created in Notion)
        'auto_apply': _get_prop_checkbox(props, 'Auto-apply'),
        'apply_status': _get_prop_select(props, 'Apply Status'),
        'apply_channel': _get_prop_select(props, 'Apply Channel'),
        'applied_at': _get_prop_date(props, 'Applied At'),
        'applied': _get_prop_checkbox(props, 'Applied?'),
    }


def filter_pending(jobs: list, min_score: int) -> list:
    """Return jobs that should be processed by auto_responder."""
    out = []
    for j in jobs:
        if not j.get('auto_apply', False):
            continue
        status = j.get('apply_status', '')
        if status and status != 'pending':
            continue
        if j.get('applied', False):
            continue
        if j.get('match_score', 0) < min_score:
            continue
        out.append(j)
    return sorted(out, key=lambda x: x.get('match_score', 0), reverse=True)


# ---------------------------------------------------------------------------
# Daily limits tracking
# ---------------------------------------------------------------------------

def _limits_path() -> Path:
    today = dt.date.today().isoformat()
    return RUNS_DIR / f'applied-{today}.json'


def load_daily_counts() -> dict:
    p = _limits_path()
    if p.exists():
        try:
            return json.loads(p.read_text())
        except Exception:
            pass
    return {}


def save_daily_counts(counts: dict) -> None:
    _limits_path().write_text(json.dumps(counts, indent=2, ensure_ascii=False))


def within_limit(counts: dict, channel: str, limits: dict) -> bool:
    limit = limits.get(channel, 999)
    return counts.get(channel, 0) < limit


def increment_count(counts: dict, channel: str) -> None:
    counts[channel] = counts.get(channel, 0) + 1


# ---------------------------------------------------------------------------
# Notion property helpers for update
# ---------------------------------------------------------------------------

def notion_select(name):
    return {'select': {'name': name}} if name else {'select': None}


def notion_rich_text(content: str) -> dict:
    c = truncate(content or '', 1900)
    return {'rich_text': [{'type': 'text', 'text': {'content': c}}]} if c else {'rich_text': []}


def notion_date(value):
    return {'date': {'start': value}} if value else {'date': None}


def build_apply_update(result, apply_status_override: str = '') -> dict:
    """Build Notion property patch for an apply result."""
    from responders.base import Result
    status = apply_status_override or result.status
    props = {
        'Apply Status': notion_select(status),
        'Apply Channel': notion_select(result.channel),
        'Apply Error': notion_rich_text(result.message if status == 'failed' else ''),
    }
    if status == 'sent':
        props['Applied?'] = {'checkbox': True}
        props['Applied At'] = notion_date(result.submitted_at[:10])
    elif status == 'needs_human':
        props['Applied At'] = notion_date(result.submitted_at[:10])
    return props


# ---------------------------------------------------------------------------
# Telegram notify
# ---------------------------------------------------------------------------

def notify_telegram(text: str, chat_id: str = TELEGRAM_CHAT_ID) -> None:
    if not chat_id:
        return
    try:
        res = subprocess.run(
            ['openclaw', 'message', 'send',
             '--channel', 'telegram', '--target', chat_id, '--message', text],
            capture_output=True, text=True, timeout=20,
        )
        if res.returncode != 0:
            log(f'[tg] notify failed: {res.stderr.strip()}')
    except Exception as exc:
        log(f'[tg] notify error: {exc}')


def build_summary(results: list, dry_run: bool) -> str:
    total = len(results)
    if total == 0:
        return '🤖 Auto-responder: нет вакансий для отклика.'

    sent = [r for r in results if r['result'].status == 'sent']
    needs_human = [r for r in results if r['result'].status == 'needs_human']
    failed = [r for r in results if r['result'].status == 'failed']
    skipped = [r for r in results if r['result'].status == 'skipped']

    prefix = '[dry-run] ' if dry_run else ''
    lines = [f'🤖 {prefix}Auto-responder завершён. Обработано: {total}']
    if sent:
        lines.append(f'✅ Отправлено автоматом: {len(sent)}')
        for r in sent[:5]:
            lines.append(f'  • {r["company"]} — {r["role"]} [{r["result"].channel}]')
    if needs_human:
        lines.append(f'👆 Ожидают ручного отклика: {len(needs_human)}')
        for r in needs_human[:3]:
            lines.append(f'  • {r["company"]} — {r["role"]}')
    if failed:
        lines.append(f'❌ Ошибки: {len(failed)}')
        for r in failed[:3]:
            lines.append(f'  • {r["company"]}: {r["result"].message[:60]}')
    if skipped:
        lines.append(f'⏭ Пропущено (лимит/нет контакта): {len(skipped)}')
    return '\n'.join(lines)


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------

def select_responder(job: dict, responders: list):
    """Return the first responder that can_handle the job."""
    for r in responders:
        if r.can_handle(job):
            return r
    return None


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args():
    p = argparse.ArgumentParser(description='Auto-respond to Notion job vacancies')
    p.add_argument('--dry-run', action='store_true',
                   help='Print plan without sending anything')
    p.add_argument('--min-score', type=int, default=70,
                   help='Minimum match_score to process (default: 70)')
    p.add_argument('--limit', type=int, default=0,
                   help='Max jobs to process per run (0 = unlimited)')
    p.add_argument('--only-channel', default='',
                   help='Process only this channel (email|lever|greenhouse|ashby|telegram|manual)')
    p.add_argument('--no-notify', action='store_true',
                   help='Do not send Telegram summary')
    p.add_argument('--notion-data-source-id', default='',
                   help='Override Notion data source ID')
    p.add_argument('--notion-database-id', default='',
                   help='Override Notion database ID')
    p.add_argument('--just-new', action='store_true',
                   help='Only process jobs found today (date_found = today)')
    return p.parse_args()


def main():
    for env_path in ENV_CANDIDATES:
        if env_path and env_path.exists():
            load_env(env_path)
            break

    args = parse_args()

    # Load profile
    profile_path = WORK_DIR / 'profile' / 'profile.json'
    profile = json.loads(profile_path.read_text(encoding='utf-8')) if profile_path.exists() else {}

    # Resolve runtime secrets into profile dict (never in profile.json)
    profile['_career_email'] = env(profile.get('career_email_env', 'CAREER_EMAIL'))
    profile['_smtp_host'] = env(profile.get('career_smtp_host_env', 'CAREER_SMTP_HOST'), 'smtp.gmail.com')
    profile['_smtp_port'] = int(env(profile.get('career_smtp_port_env', 'CAREER_SMTP_PORT'), '465'))
    profile['_smtp_password'] = env(profile.get('career_smtp_password_env', 'CAREER_SMTP_PASSWORD'))

    daily_limits = profile.get('daily_limits', {'email': 5, 'telegram': 3, 'ats': 10, 'manual': 50})
    # ATS channels share the same 'ats' limit counter
    ats_channels = {'lever', 'greenhouse', 'ashby'}

    min_score = args.min_score or profile.get('min_score', 70)
    notion_key = env('NOTION_API_KEY')
    if not notion_key:
        log('[auto_responder] NOTION_API_KEY not set — abort')
        sys.exit(1)

    data_source_id = args.notion_data_source_id or env(
        'JOB_PIPELINE_NOTION_DATA_SOURCE_ID', DEFAULT_NOTION_DATA_SOURCE_ID)
    database_id = args.notion_database_id or env(
        'JOB_PIPELINE_NOTION_DATABASE_ID', DEFAULT_NOTION_DATABASE_ID)

    notion = NotionClient(notion_key, data_source_id, database_id)

    # Build responders (in routing priority order)
    sys.path.insert(0, str(WORK_DIR))
    from responders.telegram_responder import TelegramResponder
    from responders.lever_responder import LeverResponder
    from responders.greenhouse_responder import GreenhouseResponder
    from responders.ashby_responder import AshbyResponder
    from responders.email_responder import EmailResponder
    from responders.manual_queue import ManualQueueResponder

    tg_sessions = WORK_DIR / 'tg_sessions'
    chat_id = env('JOB_PIPELINE_TELEGRAM_CHAT_ID', TELEGRAM_CHAT_ID)

    all_responders = [
        TelegramResponder(tg_sessions, env('TG_API_ID'), env('TG_API_HASH')),
        LeverResponder(),
        GreenhouseResponder(),
        AshbyResponder(),
        EmailResponder(
            smtp_host=profile['_smtp_host'],
            smtp_port=profile['_smtp_port'],
            sender=profile['_career_email'],
            password=profile['_smtp_password'],
        ),
        ManualQueueResponder(chat_id=chat_id),
    ]

    if args.only_channel:
        all_responders = [r for r in all_responders if r.name == args.only_channel]
        if not all_responders:
            log(f'[auto_responder] unknown channel: {args.only_channel}')
            sys.exit(1)

    # Fetch and filter Notion pages
    log('[auto_responder] Fetching Notion pages...')
    try:
        pages = notion.query_all_pages()
    except Exception as exc:
        log(f'[auto_responder] Notion fetch failed: {exc}')
        sys.exit(1)

    log(f'[auto_responder] Total Notion pages: {len(pages)}')
    jobs = [page_to_job(p) for p in pages]
    pending = filter_pending(jobs, min_score)

    if args.just_new:
        today = dt.date.today().isoformat()
        pending = [j for j in pending if j.get('date_found', '') == today]

    log(f'[auto_responder] Pending (score≥{min_score}, auto_apply=true): {len(pending)}')

    if args.limit:
        pending = pending[:args.limit]

    if not pending:
        log('[auto_responder] Nothing to process.')
        if not args.no_notify:
            notify_telegram('🤖 Auto-responder: нет вакансий для отклика.', chat_id)
        return

    # Load / init daily counters
    counts = load_daily_counts()
    results_log = []

    for job in pending:
        company = job.get('company', '?')
        role = job.get('role', '?')
        score = job.get('match_score', 0)
        page_id = job.get('notion_page_id', '')

        responder = select_responder(job, all_responders)
        if not responder:
            log(f'[auto_responder] No responder for {company} — {role}')
            continue

        # Check daily limit
        limit_key = 'ats' if responder.name in ats_channels else responder.name
        if not within_limit(counts, limit_key, daily_limits):
            log(f'[auto_responder] Daily limit reached for channel={responder.name}, skipping {company}')
            from responders.base import Result
            result = Result(status='skipped', channel=responder.name,
                            message=f'daily limit reached ({daily_limits.get(limit_key)})',
                            submitted_at=now_iso())
        else:
            log(f'[auto_responder] [{responder.name}] {company} — {role} (score={score})')
            result = responder.submit(job, profile, dry_run=args.dry_run)
            if result.status in ('sent', 'needs_human') and not args.dry_run:
                increment_count(counts, limit_key)

        results_log.append({
            'company': company,
            'role': role,
            'url': job.get('url', ''),
            'score': score,
            'channel': result.channel,
            'result': result,
        })

        # Update Notion (skip on dry-run or if no page_id)
        if not args.dry_run and page_id:
            try:
                props = build_apply_update(result)
                notion.update_page(page_id, props)
                log(f'[auto_responder] Notion updated: {company} → {result.status}')
            except Exception as exc:
                log(f'[auto_responder] Notion update failed for {company}: {exc}')

    # Persist daily counters
    if not args.dry_run:
        save_daily_counts(counts)

    # Save run log
    run_ts = now_iso().replace(':', '').replace('-', '')[:15]
    log_path = RUNS_DIR / f'applied-run-{run_ts}.json'
    log_data = {
        'ran_at': now_iso(),
        'dry_run': args.dry_run,
        'min_score': min_score,
        'processed': len(results_log),
        'items': [
            {
                'company': r['company'],
                'role': r['role'],
                'url': r['url'],
                'score': r['score'],
                'channel': r['result'].channel,
                'status': r['result'].status,
                'message': r['result'].message,
                'submitted_at': r['result'].submitted_at,
            }
            for r in results_log
        ],
    }
    log_path.write_text(json.dumps(log_data, indent=2, ensure_ascii=False))
    log(f'[auto_responder] Log saved: {log_path.name}')

    # Telegram summary
    if not args.no_notify:
        summary = build_summary(results_log, args.dry_run)
        notify_telegram(summary, chat_id)

    log('[auto_responder] Done.')


if __name__ == '__main__':
    main()
