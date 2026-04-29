#!/usr/bin/env python3
"""
Telegram vacancy collector.

Собирает вакансии из Telegram каналов и сохраняет в формате,
совместимом с vacancy_pipeline.py (те же поля что у hh_search/habr_search).

Использование:
    # Первый раз — авторизация (нужен телефон)
    python3 tg_collector.py --auth

    # Собрать историю канала (последние N сообщений)
    python3 tg_collector.py --channel @qa_jobs_ru --limit 500

    # Собрать из ядра лучших каналов
    python3 tg_collector.py --group core-high-signal

    # Запустить pipeline сразу после сбора
    python3 tg_collector.py --group core-high-signal --run-pipeline

Требует в .env:
    TG_API_ID=12345
    TG_API_HASH=abcdef...
    TG_PHONE=<your_phone>   (опционально, если не передавать интерактивно)
"""

import os, sys, json, re, asyncio, hashlib, datetime, argparse, shutil, html
from pathlib import Path
from typing import List, Optional

# ── Конфигурация каналов ──────────────────────────────────────────────────────
# Добавляй сюда каналы по мере нахождения. Можно хранить username, числовой ID
# или полную ссылку `https://t.me/...` — коллектор сам нормализует.
#
# Идея групп:
# - HIGH_SIGNAL: наиболее вероятные каналы с прямыми QA-вакансиями
# - MIXED_SIGNAL: общие IT/remote/junior каналы, где QA встречается регулярно
# - NOISY_SIGNAL: чаты, флад, резюме, обсуждения и каналы с высоким уровнем шума


def _dedupe_keep_order(values: List[str]) -> List[str]:
    seen = set()
    result = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result


HIGH_SIGNAL_CHANNELS = _dedupe_keep_order([
    'https://t.me/qa_jobs',
    'https://t.me/qa_vacancies',
    'https://t.me/forallqa',
    'https://t.me/qa_work',
    'https://t.me/work_for_qa',
    'https://t.me/qa_jobs_rabota',
    'https://t.me/ingamejob_qa',
    'https://t.me/qa_engineer_jobs',
    'https://t.me/qa_junior_jobs',
    'https://t.me/junior_qa_jobs',
    'https://t.me/qa_manual',
    'https://t.me/qa_automation',
    'https://t.me/manual_testing_jobs',
    'https://t.me/automation_testing_jobs',
    'https://t.me/test_engineer_jobs',
    'https://t.me/qa_rocks_jobs',
    'https://t.me/qamatch',
    'https://t.me/qavacant',
    'https://t.me/jobs_for_testers',
    'https://t.me/jobforqa',
    'https://t.me/job_for_qa',
    'https://t.me/qa_job_board',
    'https://t.me/qa_jobs_live',
    'https://t.me/qajobslive',
    'https://t.me/qajoboffer',
    'https://t.me/testerrjob',
    'https://t.me/qa_job_geeklink',
    'https://t.me/yotolabqa',
])

CORE_HIGH_SIGNAL_CHANNELS = _dedupe_keep_order([
    # Подтверждены живыми прогонами как наиболее полезные на текущем сервере.
    'https://t.me/qa_jobs',
    'https://t.me/forallqa',
    'https://t.me/ingamejob_qa',
    'https://t.me/qa_junior_jobs',
    'https://t.me/qa_automation',
    'https://t.me/jobforqa',
    'https://t.me/qajoboffer',
    'https://t.me/yotolabqa',
])

MIXED_SIGNAL_CHANNELS = _dedupe_keep_order([
    'https://t.me/qa_ru',
    'https://t.me/qa_chillout_jobs',
    'https://t.me/automation_testing',
    'https://t.me/testing_jobs_world',
    'https://t.me/testing_life',
    'https://t.me/testerslife',
    'https://t.me/serious_tester',
    'https://t.me/qarocks',
    'https://t.me/qa_sklad',
    'https://t.me/qapedia',
    'https://t.me/qa_channel',
    'https://t.me/qa_zone',
    'https://t.me/qa_connect',
    'https://t.me/qaconnect',
    'https://t.me/qa_team_jobs',
    'https://t.me/qa_hiring',
    'https://t.me/qa_recruitment',
    'https://t.me/qa_openings',
    'https://t.me/it_vakansii_jobs',
    'https://t.me/job_in_it',
    'https://t.me/jobs_code',
    'https://t.me/telegram_it_job',
    'https://t.me/dev_jobs',
    'https://t.me/it_jobs_kz',
    'https://t.me/workitkz',
    'https://t.me/itjobschannel',
    'https://t.me/it_jobs_world',
    'https://t.me/it_jobs_daily',
    'https://t.me/it_jobs_today',
    'https://t.me/it_jobs_news',
    'https://t.me/it_jobs_global',
    'https://t.me/jobs_telegram_it',
    'https://t.me/it_vacancies',
    'https://t.me/it_job_board',
    'https://t.me/kz_jobs',
    'https://t.me/digitaljobs',
    'https://t.me/startup_jobs',
    'https://t.me/product_jobs',
    'https://t.me/remote_it_jobs',
    'https://t.me/remote_jobs_it',
    'https://t.me/remote_jobs_ru',
    'https://t.me/remotejob_ru',
    'https://t.me/jobs_it_remote',
    'https://t.me/remote_qa_jobs',
    'https://t.me/qa_remote_world',
    'https://t.me/remocate',
    'https://t.me/relocate_it',
    'https://t.me/it_relocation',
    'https://t.me/it_relocation_jobs',
    'https://t.me/global_it_jobs',
    'https://t.me/relocation_jobs',
    'https://t.me/junior_jobs_it',
    'https://t.me/internships_it',
    'https://t.me/it_jobs_junior',
    'https://t.me/trainee_jobs_it',
    'https://t.me/qa_juniors',
    'https://t.me/junior_it_jobs',
    'https://t.me/it_career_jobs',
])

NOISY_SIGNAL_CHANNELS = _dedupe_keep_order([
    'https://t.me/qa_resumes',
    'https://t.me/qa_bad_company',
    'https://t.me/qaflood',
    'https://t.me/qa_jobs_chat',
    'https://t.me/qa_manual_chat',
    'https://t.me/qa_automation_chat',
    'https://t.me/qa_discussion',
    'https://t.me/qa_network',
    'https://t.me/yotolabchatqa',
])

CHANNEL_GROUPS = {
    'core-high-signal': CORE_HIGH_SIGNAL_CHANNELS,
    'high-signal': HIGH_SIGNAL_CHANNELS,
    'mixed': MIXED_SIGNAL_CHANNELS,
    'noisy': NOISY_SIGNAL_CHANNELS,
    'all': _dedupe_keep_order(HIGH_SIGNAL_CHANNELS + MIXED_SIGNAL_CHANNELS + NOISY_SIGNAL_CHANNELS),
}

DEFAULT_CHANNELS = CHANNEL_GROUPS['all']

# ── Пути ─────────────────────────────────────────────────────────────────────
BASE_DIR    = Path(__file__).parent
ENV_CANDIDATES = [
    Path(os.getenv('JOB_PIPELINE_ENV_FILE', '')).expanduser() if os.getenv('JOB_PIPELINE_ENV_FILE') else None,
    BASE_DIR / '.env',
    BASE_DIR / '../../.env',
    Path.cwd() / '.env',
    Path('/root/.hermes/.env'),
]
SESSION_DIR      = BASE_DIR / 'tg_sessions'
OUTPUT_DIR       = BASE_DIR / 'runs'
SEEN_FILE        = BASE_DIR / 'tg_seen.json'         # дедупликация для коллектора (--all)
SEEN_FILE_MONITOR = BASE_DIR / 'tg_seen_monitor.json'  # отдельный seen для монитора

SESSION_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# ── Загрузка .env ─────────────────────────────────────────────────────────────
def load_env():
    # Читаем первый найденный env-файл; непустые значения имеют приоритет над пустыми
    for env_path in ENV_CANDIDATES:
        if not env_path:
            continue
        try:
            if not env_path.exists():
                continue
            for line in env_path.read_text().splitlines():
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    k, _, v = line.partition('=')
                    k, v = k.strip(), v.strip()
                    # Перезаписываем только если текущее значение пустое
                    if v and not os.environ.get(k):
                        os.environ[k] = v
            break
        except (OSError, PermissionError):
            continue

load_env()

TG_API_ID   = os.environ.get('TG_API_ID', '')
TG_API_HASH = os.environ.get('TG_API_HASH', '')
TG_PHONE    = os.environ.get('TG_PHONE', '')


def normalize_channel_ref(channel: str) -> str:
    channel = (channel or '').strip()
    if not channel:
        return channel
    if channel.startswith('https://t.me/'):
        slug = channel.split('https://t.me/', 1)[1].strip('/')
        return f'@{slug}' if slug else channel
    if channel.startswith('http://t.me/'):
        slug = channel.split('http://t.me/', 1)[1].strip('/')
        return f'@{slug}' if slug else channel
    if channel.startswith('@'):
        return channel
    return f'@{channel}'


def prepare_runtime_session(base_name: str = 'vacancy_collector') -> str:
    """Create an isolated runtime copy of the Telethon session.

    This avoids sqlite `database is locked` issues when previous runs crash or
    when a session journal file is left behind.
    """
    source = SESSION_DIR / f'{base_name}.session'
    runtime = SESSION_DIR / f'{base_name}_runtime_{os.getpid()}.session'
    if source.exists():
        shutil.copy2(source, runtime)
    return str(runtime.with_suffix(''))

# ── Паттерны для извлечения данных вакансии ───────────────────────────────────

# Слова, которые ДОЛЖНЫ быть в вакансии (нужно >= 2 совпадений)
_VACANCY_KEYWORDS = [
    'вакансия', 'vacancy', 'hiring', 'ищем', 'требуется', 'нужен', 'нужна',
    'открыта позиция', 'открытая позиция', 'приглашаем', 'рассматриваем',
    'job', 'position', 'opportunity', 'we are hiring', 'join our',
    'QA', 'тестировщик', 'тестирование', 'qa engineer', 'qa analyst',
    'manual', 'automation', 'sdet', 'quality assurance',
    'зарплата', 'зп ', 'оклад', 'salary', 'опыт от', 'опыт работы',
    'резюме', 'откликнуться', 'отклик', 'отправить резюме', 'собеседование',
]

# Стоп-слова — сообщение про курс/рекламу/статью, НЕ вакансия
_SPAM_KEYWORDS = [
    'курс ', 'курсы ', 'обучение qa', 'научим', 'записывайся', 'регистрируйся',
    'бесплатный вебинар', 'вебинар ', 'онлайн-курс', 'bootcamp', 'интенсив',
    'промокод', 'скидка %', 'реклама', 'спонсор',
    'читать статью', 'полная статья', 'наша статья', 'в нашем блоге',
    'подписывайся', 'подписывайтесь на канал', 'поставьте лайк',
    'репост', 'поделитесь', 'channel', 'telegram.me/+',
    'инструмент для', 'инструменты для', 'playwright —', 'selenium —',
    'топ-', 'топ ', 'чеклист', 'шпаргалка', 'шаблон резюме',
]


def is_vacancy_message(text: str) -> bool:
    """Проверка — это вакансия, а не реклама/статья/курс."""
    text_lower = text.lower()

    # Сначала проверяем стоп-слова — если есть хотя бы одно, сразу отклоняем
    for spam in _SPAM_KEYWORDS:
        if spam.lower() in text_lower:
            return False

    # Затем считаем совпадения с ключевыми словами вакансии
    hits = sum(1 for kw in _VACANCY_KEYWORDS if kw.lower() in text_lower)
    return hits >= 2


_SALARY_RE = re.compile(
    r'(?:зарплата|salary|зп|оклад|от|до|up\s+to|from)?\s*'
    r'(\d[\d\s]{2,8}\d)\s*'
    r'(₽|руб|rub|usd|\$|€|eur|kzt|тг)',
    re.IGNORECASE
)

_URL_RE = re.compile(r'https?://\S+')
_MARKDOWN_LINK_RE = re.compile(r'\[[^\]]+\]\((https?://[^)\s]+)\)')

_COMPANY_RE = re.compile(
    r'(?:компания|company|работодатель|нанимает|команда)\s*[:\-—]?\s*([^\n,]{3,50})',
    re.IGNORECASE
)


def extract_salary(text: str) -> Optional[str]:
    m = _SALARY_RE.search(text)
    if m:
        amount = m.group(1).replace(' ', '')
        currency = m.group(2)
        return f'{amount} {currency}'
    return None


def extract_urls(text: str) -> List[str]:
    found = []
    found.extend(_MARKDOWN_LINK_RE.findall(text))
    found.extend(_URL_RE.findall(text))

    clean = []
    seen = set()
    for u in found:
        u = html.unescape(u.strip())
        if '](' in u:
            u = u.split('](', 1)[0]
        if ')(' in u:
            u = u.split(')(', 1)[0]
        u = re.sub(r'[\]\)\.,;!]+$', '', u)
        u = re.sub(r'[>\]]+$', '', u)
        if not u.startswith('http'):
            continue
        if u not in seen:
            seen.add(u)
            clean.append(u)
    return clean


def choose_vacancy_url(urls: List[str], channel_username: str, msg_id: int) -> str:
    if not urls:
        return f'https://t.me/{channel_username.lstrip("@")}/{msg_id}'

    priority_patterns = [
        r'ingamejob\.com/job/',
        r'talanto\.work/jobs/',
        r'getmatch\.ru/vacancies/',
        r'geekjob\.ru/vacanc',
        r'grintern\.ru',
        r'rabota\.sber\.ru/search/',
        r'jobs\.lever\.co/.+/.+',
        r'boards\.greenhouse\.io/.+/.+',
        r'ashbyhq\.com/.+/jobs/.+',
        r'linkedin\.com/jobs/view/',
    ]
    low_priority_patterns = [
        r'telegraph\.controller\.bot/',
        r'telegra\.ph/',
        r'teletype\.in/',
        r'utm\.io/',
        r't\.me/',
        r'max\.ru/',
        r'vc\.ru/',
        r'medium\.com/',
        r'linkedin\.com/posts/',
        r'ingamejob\.com/en/?$',
        r'^https?://(?:www\.)?valuesvalue\.com/?$',
        r'^https?://(?:www\.)?enchantstartup\.com/?$',
        r'^https?://(?:www\.)?autocrm\.ru/?$',
        r'^https?://(?:www\.)?tribe\.com\.cy/?$',
    ]

    for pattern in priority_patterns:
        for url in urls:
            if re.search(pattern, url, re.I):
                return url

    for url in urls:
        if not any(re.search(pattern, url, re.I) for pattern in low_priority_patterns):
            return url

    return urls[0]


def extract_company(text: str) -> str:
    m = _COMPANY_RE.search(text)
    if m:
        return m.group(1).strip()
    return ''


def msg_to_vacancy(msg, channel_username: str) -> dict:
    """Конвертировать Telegram сообщение в формат pipeline вакансии."""
    text = msg.text or msg.message or ''
    date_str = msg.date.strftime('%Y-%m-%d') if msg.date else datetime.date.today().isoformat()

    urls = extract_urls(text)
    vacancy_url = choose_vacancy_url(urls, channel_username, msg.id)

    salary = extract_salary(text)
    company = extract_company(text)

    # Первая строка текста обычно — заголовок вакансии
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    title = lines[0][:200] if lines else 'Вакансия'
    description = ' '.join(lines[1:5])[:500] if len(lines) > 1 else text[:500]

    notes_parts = [f'Telegram: {channel_username}, msg_id={msg.id}']
    if salary:
        notes_parts.append(f'Зарплата: {salary}')

    return {
        'query': f'telegram:{channel_username}',
        'title': title,
        'url': vacancy_url,
        'description': description,
        'site_name': 'telegram',
        'source': 'telegram',
        'page_excerpt': text[:2000],
        'location_hint': '',
        'employer': company,
        'date_found': date_str,
        'tg_channel': channel_username,
        'tg_msg_id': msg.id,
        'salary_hint': salary or '',
    }


def load_seen() -> set:
    if SEEN_FILE.exists():
        data = json.loads(SEEN_FILE.read_text())
        return set(data.get('seen', []))
    return set()


def save_seen(seen: set, keep_days: int = 30):
    """Сохранить seen. Записи старше keep_days дней удаляем автоматически.

    Формат ключа: 'channel:msg_id' — не содержит даты, поэтому
    мы просто ограничиваем размер файла: храним только последние 50 000 записей.
    """
    if len(seen) > 50_000:
        # Оставляем последние 50k (set не упорядочен, но старые каналы отвалятся сами)
        seen = set(list(seen)[-50_000:])
    SEEN_FILE.write_text(json.dumps({'seen': list(seen)}, ensure_ascii=False))


# ── Основной коллектор ────────────────────────────────────────────────────────
async def collect_channel(client, channel: str, limit: int, seen: set,
                          cutoff: Optional[datetime.datetime] = None) -> List[dict]:
    """Собрать вакансии из одного канала.

    cutoff — если задан, останавливаемся как только видим сообщение старше этой даты.
    Telethon отдаёт сообщения от новых к старым, поэтому break безопасен.
    """
    from telethon.errors import ChannelPrivateError, UsernameNotOccupiedError, FloodWaitError
    vacancies = []
    channel_ref = normalize_channel_ref(channel)
    try:
        entity = await client.get_entity(channel_ref)
        count = 0
        skipped_old = 0
        async for msg in client.iter_messages(entity, limit=limit):
            if not msg.text and not msg.message:
                continue
            # Фильтр по дате — как только сообщение старше cutoff, дальше не идём
            if cutoff and msg.date:
                msg_dt = msg.date.replace(tzinfo=None)
                if msg_dt < cutoff:
                    skipped_old += 1
                    break
            # Дедупликация по msg_id
            msg_key = f'{channel_ref}:{msg.id}'
            if msg_key in seen:
                continue
            text = msg.text or msg.message or ''
            if not is_vacancy_message(text):
                seen.add(msg_key)  # помечаем как виденное чтобы не проверять снова
                continue
            vacancy = msg_to_vacancy(msg, channel_ref)
            vacancies.append(vacancy)
            seen.add(msg_key)
            count += 1
        date_info = f', cutoff={cutoff.date()}' if cutoff else ''
        print(f'  {channel_ref}: {count} новых вакансий{date_info}')
    except ChannelPrivateError:
        print(f'  {channel_ref}: канал приватный — пропускаем')
    except UsernameNotOccupiedError:
        print(f'  {channel_ref}: канал не найден — пропускаем')
    except FloodWaitError as e:
        print(f'  {channel_ref}: flood wait {e.seconds}s — пропускаем')
    except Exception as e:
        print(f'  {channel_ref}: ошибка — {e}')
    return vacancies


async def do_auth(code: str = None, password: str = None):
    """Авторизация. Первый вызов отправляет код. Второй вызов с --code завершает."""
    from telethon import TelegramClient

    if not TG_API_ID or not TG_API_HASH:
        print('ERROR: TG_API_ID и TG_API_HASH не установлены в .env')
        sys.exit(1)

    phone = TG_PHONE
    if not phone:
        print('ERROR: TG_PHONE не установлен. Добавь его в .env перед авторизацией.')
        await client.disconnect()
        sys.exit(1)
    session_path = str(SESSION_DIR / 'vacancy_collector')
    client = TelegramClient(session_path, int(TG_API_ID), TG_API_HASH)
    await client.connect()

    if await client.is_user_authorized():
        me = await client.get_me()
        print(f'✓ Уже авторизован как: {me.first_name} (@{me.username})')
        await client.disconnect()
        return

    # Всегда вызываем send_code_request чтобы получить phone_code_hash
    # Если код уже был отправлен недавно — Telegram не шлёт новый SMS
    sent = await client.send_code_request(phone)

    if not code:
        print(f'✓ Код отправлен на {phone}')
        print(f'Теперь запусти:')
        print(f'  python3 tg_collector.py --auth --code XXXXX')
        await client.disconnect()
        return

    # Войти с кодом
    try:
        await client.sign_in(phone, code, phone_code_hash=sent.phone_code_hash)
    except Exception as e:
        if 'SessionPasswordNeeded' in type(e).__name__:
            if not password:
                print('Требуется пароль 2FA. Запусти:')
                print(f'  python3 tg_collector.py --auth --code {code} --password ТВОЙ_ПАРОЛЬ')
                await client.disconnect()
                return
            await client.sign_in(password=password)
        else:
            raise
    me = await client.get_me()
    print(f'✓ Авторизован как: {me.first_name} (@{me.username})')
    print('Сессия сохранена. Теперь можно запускать: python3 tg_collector.py --group core-high-signal')
    await client.disconnect()


async def run_collector(channels: List[str], limit: int,
                        days: Optional[int] = None) -> List[dict]:
    from telethon import TelegramClient

    if not TG_API_ID or not TG_API_HASH:
        print('ERROR: TG_API_ID и TG_API_HASH не установлены в .env')
        sys.exit(1)

    cutoff = None
    if days:
        cutoff = datetime.datetime.now(datetime.UTC).replace(tzinfo=None) - datetime.timedelta(days=days)

    session_path = prepare_runtime_session('vacancy_collector')
    client = TelegramClient(session_path, int(TG_API_ID), TG_API_HASH)

    seen = load_seen()
    all_vacancies = []

    await client.connect()
    if not await client.is_user_authorized():
        print('Сессия не найдена. Запусти сначала: python3 tg_collector.py --auth')
        await client.disconnect()
        sys.exit(1)

    days_info = f', последние {days} дн.' if days else ''
    print(f'Собираем вакансии из {len(channels)} каналов (limit={limit}{days_info})...')
    for channel in channels:
        vacancies = await collect_channel(client, channel, limit, seen, cutoff=cutoff)
        all_vacancies.extend(vacancies)

    await client.disconnect()
    runtime_session = Path(f'{session_path}.session')
    runtime_journal = Path(f'{session_path}.session-journal')
    if runtime_session.exists():
        runtime_session.unlink()
    if runtime_journal.exists():
        runtime_journal.unlink()
    save_seen(seen)
    return all_vacancies


# ── Сохранение результата ─────────────────────────────────────────────────────
def save_results(vacancies: List[dict], channels: Optional[List[str]] = None) -> Path:
    ts = datetime.datetime.now(datetime.UTC).strftime('%Y%m%dT%H%M%SZ')
    out_path = OUTPUT_DIR / f'tg-{ts}.json'
    result = {
        'ran_at': datetime.datetime.now(datetime.UTC).isoformat().replace('+00:00', 'Z'),
        'source': 'telegram',
        'channels': channels or DEFAULT_CHANNELS,
        'jobs_raw': vacancies,
        'total': len(vacancies),
    }
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(f'Сохранено: {out_path} ({len(vacancies)} вакансий)')
    return out_path


async def run_monitor(channels: List[str]):
    """Постоянный мониторинг — ловит новые сообщения в реальном времени."""
    from telethon import TelegramClient, events

    if not TG_API_ID or not TG_API_HASH:
        print('ERROR: TG_API_ID и TG_API_HASH не установлены')
        sys.exit(1)

    session_path = str(SESSION_DIR / 'vacancy_collector')
    client = TelegramClient(session_path, int(TG_API_ID), TG_API_HASH)

    await client.connect()
    if not await client.is_user_authorized():
        print('Сессия не найдена. Запусти: python3 tg_collector.py --auth')
        await client.disconnect()
        sys.exit(1)

    me = await client.get_me()
    print(f'[monitor] Запущен как @{me.username}')
    print(f'[monitor] Слушаем {len(channels)} каналов...')

    # Монитор использует свой seen-файл — не пересекается с коллектором (--all)
    seen = set()
    if SEEN_FILE_MONITOR.exists():
        seen = set(json.loads(SEEN_FILE_MONITOR.read_text()).get('seen', []))

    # Резолвим entity для каждого канала
    channel_entities = []
    for ch in channels:
        channel_ref = normalize_channel_ref(ch)
        try:
            entity = await client.get_entity(channel_ref)
            channel_entities.append(entity)
            print(f'[monitor] ✓ {channel_ref}')
        except Exception as e:
            print(f'[monitor] ✗ {channel_ref}: {e}')

    if not channel_entities:
        print('[monitor] Нет доступных каналов')
        await client.disconnect()
        return

    @client.on(events.NewMessage(chats=channel_entities))
    async def handler(event):
        msg = event.message
        text = msg.text or msg.message or ''
        if not text or not is_vacancy_message(text):
            return

        channel_username = getattr(event.chat, 'username', None) or str(event.chat_id)
        msg_key = f'@{channel_username}:{msg.id}'
        if msg_key in seen:
            return

        vacancy = msg_to_vacancy(msg, f'@{channel_username}')
        seen.add(msg_key)
        # Сохраняем в свой файл монитора
        SEEN_FILE_MONITOR.write_text(json.dumps({'seen': list(seen)}, ensure_ascii=False))

        print(f'[monitor] Новая вакансия: {vacancy["title"][:60]} ({channel_username})')

        # Сразу передаём в pipeline — не ждём накопления буфера
        _flush_to_pipeline([vacancy])

    print(f'[monitor] Ожидаем новые вакансии... (Ctrl+C для остановки)')
    await client.run_until_disconnected()


def _flush_to_pipeline(vacancies: List[dict]):
    """Сохранить буфер и передать в pipeline."""
    if not vacancies:
        return
    out_path = save_results(vacancies)
    import subprocess
    subprocess.Popen(
        [sys.executable, str(BASE_DIR / 'vacancy_pipeline.py'),
         '--tg-input', str(out_path), '--no-notify'],
        cwd=str(BASE_DIR)
    )
    print(f'[monitor] → pipeline запущен для {len(vacancies)} вакансий')


# ── CLI ───────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description='Telegram vacancy collector')
    parser.add_argument('--channel', help='Один канал (@username или ID)')
    parser.add_argument('--all', action='store_true', help='Все каналы из DEFAULT_CHANNELS')
    parser.add_argument(
        '--group',
        choices=sorted(CHANNEL_GROUPS.keys()),
        help='Группа каналов: core-high-signal, high-signal, mixed, noisy, all',
    )
    parser.add_argument('--monitor', action='store_true', help='Постоянный мониторинг новых сообщений')
    parser.add_argument('--limit', type=int, default=500, help='Максимум сообщений на канал (default: 500)')
    parser.add_argument('--days', type=int, default=30, help='Собирать только за последние N дней (default: 30, 0 = без ограничения)')
    parser.add_argument('--auth', action='store_true', help='Только авторизация')
    parser.add_argument('--code', default=None, help='Код из Telegram (для --auth)')
    parser.add_argument('--password', default=None, help='Пароль 2FA (для --auth)')
    parser.add_argument('--run-pipeline', action='store_true', help='Запустить pipeline после сбора')
    parser.add_argument('--list-channels', action='store_true', help='Показать список каналов')
    args = parser.parse_args()

    if args.list_channels:
        print('Каналы для мониторинга:')
        for group_name in ('core-high-signal', 'high-signal', 'mixed', 'noisy'):
            channels = CHANNEL_GROUPS[group_name]
            print(f'[{group_name}] {len(channels)}')
            for ch in channels:
                print(f'  {ch}')
        return

    if args.auth:
        asyncio.run(do_auth(code=args.code, password=args.password))
        return

    if args.channel:
        channels = [args.channel]
    elif args.group:
        channels = CHANNEL_GROUPS[args.group]
    else:
        channels = DEFAULT_CHANNELS

    if args.monitor:
        asyncio.run(run_monitor(channels))
        return

    if not args.channel and not args.all and not args.group:
        parser.print_help()
        return

    days = args.days if args.days > 0 else None
    vacancies = asyncio.run(run_collector(channels, args.limit, days=days))

    if not vacancies:
        print('Новых вакансий не найдено.')
        return

    out_path = save_results(vacancies, channels=channels)

    if args.run_pipeline:
        import subprocess
        print('\nЗапускаем pipeline для анализа...')
        result = subprocess.run(
            [sys.executable, str(BASE_DIR / 'vacancy_pipeline.py'),
             '--tg-input', str(out_path)],
            cwd=str(BASE_DIR)
        )
        sys.exit(result.returncode)


if __name__ == '__main__':
    main()
