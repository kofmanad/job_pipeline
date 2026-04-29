#!/usr/bin/env python3
import argparse
import datetime as dt
import html
import json
import os
import re
import socket
import sys
import time
import urllib.parse
import subprocess
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional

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
SEARCH_PROFILES_DIR = WORK_DIR / 'search_profiles'
DEFAULT_PROFILE_FILE = SEARCH_PROFILES_DIR / 'qa_manual_ru.json'

DEFAULT_NOTION_DATA_SOURCE_ID = 'a880201f-500c-834c-8ef4-878f887c2296'
DEFAULT_NOTION_DATABASE_ID = 'c820201f-500c-835b-8eb1-810efef94718'
NOTION_VERSION = '2025-09-03'
DEFAULT_MODEL = 'openrouter/free'
USER_AGENT = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0 Safari/537.36'
TELEGRAM_CHAT_ID = os.getenv('JOB_PIPELINE_TELEGRAM_CHAT_ID', '178595099')
TG_URL_RE = re.compile(r'https?://\S+')
TG_MARKDOWN_LINK_RE = re.compile(r'\[[^\]]+\]\((https?://[^)\s]+)\)')

NOTION_AUTO_APPLY_FIELDS = {
    'Auto-apply',
    'Apply Status',
    'Apply Channel',
    'Apply Error',
    'Applied At',
}

NOTION_CORE_CREATE_FIELDS = {
    'Status',
    'Resume Version',
    'Applied?',
    'Rejected?',
    'Interview?',
    'Offer?',
    'Got Reply?',
    'Follow-up Date',
}

NOTION_REQUIRED_FIELDS = {'Company', 'Role', 'URL'}

def _legacy_default_profile() -> dict:
    return {
        'profile_name': 'qa_manual_ru',
        'summary': 'Transition to Junior QA Engineer. Product Marketing Manager with hands-on UAT, functional testing, API testing, and test documentation experience from production environment.',
        'role_families': [
            'junior qa engineer',
            'manual qa engineer',
            'qa analyst',
            'test analyst',
            'uat tester',
            'quality assurance specialist',
            'product qa',
            'software tester',
            'junior test engineer',
            'qa trainee',
            'qa intern',
        ],
        'locations': ['remote', 'worldwide', 'any country', 'russian-speaking', 'europe', 'cis'],
        'languages': ['russian', 'english'],
        'preferences': [
            'manual testing',
            'functional testing',
            'UAT / acceptance testing',
            'API testing',
            'product/business logic validation',
            'e-commerce / fintech / marketplace',
            'junior friendly roles',
        ],
        'avoid': ['pure automation-only roles', 'senior-only roles', 'generic category pages'],
        'candidate_bio': """Кандидат: переход с позиции Product Marketing Manager на Junior QA Engineer.

Текущая позиция: Product Marketing Manager, nstashop.kz (Алматы), февраль 2024 — настоящее время.
QA-релевантный опыт (выполнял в рамках роли):
- Функциональное и приёмочное тестирование (UAT) новых фич перед релизом: выявлял критические дефекты в бизнес-логике и UI, предотвращая попадание ошибок в продакшн.
- Составлял и проверял пользовательские сценарии для ключевых потоков (воронка продаж, оформление заказа, платёжные сценарии). Писал тест-кейсы и чек-листы.
- Тестирование API-интеграций: проверка корректности запросов/ответов, статус-кодов и структуры данных.
- Настройка и вывод интеграций с агрегаторами (Яндекс, Volt, Халык, Glovo) — полный цикл от тестирования до запуска.
- Формализация Acceptance Criteria для новых фич: снизил количество переделок между командами.
- Анализ пользовательских путей (CJM) на основе продуктовой аналитики: приоритизация тест-сценариев по влиянию на конверсию.
- Выстроил процесс передачи баг-репортов между дизайном, разработкой и бизнесом — ускорил цикл исправления дефектов.

Предыдущий опыт: Руководитель направления BI-решений, Первый БИТ (Москва), август 2021 — апрель 2022.
- Анализировал требования клиентов, контролировал качество материалов и решений.
- Координировал команду для внедрения BI-решений, отслеживая каждый этап разработки и внедрения.
- Участвовал в разработке и тестировании новых функций.

Целевая позиция: Junior QA Engineer (manual), удалённо или в любой стране, главное чтобы вакансия была на русском языке или позволяла отклик/работу на русском.
Ключевые сильные стороны: реальный опыт UAT/функционального тестирования в продакшн-среде, знание API-тестирования, написание тестовой документации, понимание бизнес-процессов и продуктовой логики.
""",
        'cover_letter_language': 'russian',
        'letter_signature': 'Сергей',
        'fallback_queries': [
            'junior qa инженер удаленно site:hh.ru/vacancy',
            'ручной тестировщик удаленно site:hh.ru/vacancy',
            'тестировщик junior удаленно site:career.habr.com/vacancies',
            'qa аналитик удаленно site:career.habr.com/vacancies',
            'ручное тестирование junior site:hh.ru/vacancy',
            'qa engineer удаленно site:career.habr.com/vacancies',
            'тестировщик удаленно site:djinni.co',
            'manual qa удаленно site:djinni.co',
            'qa tester project remote на русском',
            'фриланс тестировщик сайта удаленно',
            'project qa tester remote russian language',
            'junior qa engineer remote site:linkedin.com/jobs/view',
            'manual qa engineer remote russian language site:linkedin.com/jobs/view',
            'uat tester remote site:jobs.lever.co',
            'junior qa engineer remote site:boards.greenhouse.io',
            'quality assurance specialist remote site:ashbyhq.com',
            'software tester remote site:jobs.lever.co',
            'junior qa engineer remote site:wellfound.com/jobs',
            'manual qa remote russian speaking site:jobs.lever.co',
        ],
        'hh_search_texts': [
            'junior qa engineer',
            'manual qa',
            'qa analyst',
            'тестировщик junior',
            'ручное тестирование',
            'qa инженер',
            'test analyst',
            'uat тестировщик',
            'тестировщик удаленно',
            'qa специалист',
            'junior tester',
            'приемочное тестирование',
        ],
        'habr_search_texts': [
            'junior qa',
            'manual qa',
            'qa analyst',
            'тестировщик',
            'ручное тестирование',
            'qa engineer',
            'test analyst',
        ],
        'default_direct_sources': 'ingamejob,talanto,getmatch,flru,freelancehunt,weblancer,qajobboard',
        'required_patterns': [
            r'\bqa\b',
            r'quality assurance',
            r'quality control',
            r'\bqc specialist\b',
            r'\btester\b',
            r'\btest engineer\b',
            r'\bmanual qa\b',
            r'\bqa engineer\b',
            r'\bqa analyst\b',
            r'\bтестиров\w+\b',
            r'контроль качества',
        ],
        'direct_source_scoped_sources': ['talanto', 'getmatch', 'geekjob', 'grintern', 'ingamejob', 'flru', 'freelancehunt', 'weblancer', 'qajobboard'],
        'direct_source_positive_patterns': [
            r'\bqa\b',
            r'quality assurance',
            r'quality control',
            r'\bqc specialist\b',
            r'\bqa engineer\b',
            r'\bmanual qa\b',
            r'\bqa analyst\b',
            r'\btest engineer\b',
            r'\bтестиров\w+\b',
            r'инженер по тестированию',
            r'тестировщик по',
        ],
        'core_positive_patterns': ['manual qa', 'manual testing', 'ручн', 'uat', 'acceptance', 'test analyst', 'qa analyst', 'product qa'],
        'secondary_positive_patterns': ['функциональн', 'тестировщик по', 'бизнес-логик', 'чек-лист', 'тест-кейс'],
        'integration_positive_patterns': ['api', 'rest', 'postman', 'интеграц'],
        'remote_patterns': ['remote', 'удален', 'worldwide', 'any country'],
        'language_patterns': ['рус', 'russian speaking', 'на русском', 'русскоязыч'],
        'seniority_patterns': ['senior', 'sr.', ' sr ', 'lead', 'manager', 'head of', 'director', 'principal', 'staff engineer', 'architect', 'team lead'],
        'exclude_patterns': ['senior', 'lead', 'automation only', 'sdet', 'performance engineer', 'expert'],
        'automation_negative_patterns': ['automation', 'aqa', 'playwright', 'jest', 'selenium', 'cypress', 'autotest', 'автотест'],
        'automation_intern_negative_patterns': ['automation', 'aqa', 'playwright', 'selenium', 'typescript', 'c#', 'java'],
        'hard_exclude_patterns': ['head of qa', 'qa lead', 'lead qa', 'qa manager', 'test manager', 'director of qa', 'руководитель группы тестирования', 'руководитель тестирования'],
        'source_priority': {'telegram': 12, 'hh.ru': 12, 'habr': 12, 'flru': 12, 'weblancer': 12, 'freelancehunt': 12, 'djinni': 8, 'getmatch': 8, 'geekjob': 8, 'grintern': 8, 'talanto': 5, 'ingamejob': 5},
    }


def log(msg: str) -> None:
    print(msg, file=sys.stderr)


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding='utf-8').splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key = key.strip()
        value = value.strip()
        # Prefer explicit env files over inherited shell state so new keys take
        # effect immediately and stale session variables do not linger.
        os.environ[key] = value


for _env_path in ENV_CANDIDATES:
    if _env_path and _env_path.exists():
        load_env(_env_path)
        break


def _merge_profile_dict(base: dict, override: dict) -> dict:
    merged = dict(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            merged[key] = _merge_profile_dict(base.get(key, {}), value)
        else:
            merged[key] = value
    return merged


def _normalize_string_list(value) -> List[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def load_search_profile(path: Optional[str]) -> dict:
    profile = _legacy_default_profile()
    target = Path(path).expanduser() if path else DEFAULT_PROFILE_FILE
    if target.exists():
        try:
            loaded = json.loads(target.read_text(encoding='utf-8'))
            if isinstance(loaded, dict):
                profile = _merge_profile_dict(profile, loaded)
        except Exception as exc:
            log(f'[profile] failed to load {target}: {exc}')
    profile['role_families'] = _normalize_string_list(profile.get('role_families'))
    profile['locations'] = _normalize_string_list(profile.get('locations'))
    profile['languages'] = _normalize_string_list(profile.get('languages'))
    profile['preferences'] = _normalize_string_list(profile.get('preferences'))
    profile['avoid'] = _normalize_string_list(profile.get('avoid'))
    for key in [
        'fallback_queries',
        'hh_search_texts',
        'habr_search_texts',
        'required_patterns',
        'direct_source_positive_patterns',
        'direct_source_scoped_sources',
        'core_positive_patterns',
        'secondary_positive_patterns',
        'integration_positive_patterns',
        'remote_patterns',
        'language_patterns',
        'seniority_patterns',
        'exclude_patterns',
        'automation_negative_patterns',
        'automation_intern_negative_patterns',
        'hard_exclude_patterns',
    ]:
        profile[key] = _normalize_string_list(profile.get(key))
    profile['source_priority'] = dict(profile.get('source_priority') or {})
    profile['candidate_bio'] = str(profile.get('candidate_bio') or '')
    profile['letter_signature'] = clean_text(str(profile.get('letter_signature') or 'Кандидат')) if 'clean_text' in globals() else str(profile.get('letter_signature') or 'Кандидат')
    profile['profile_file'] = str(target)
    return profile


PROFILE = load_search_profile(os.getenv('JOB_PIPELINE_PROFILE_FILE', ''))
CANDIDATE_BIO = PROFILE.get('candidate_bio', '')


def profile_patterns(name: str) -> List[str]:
    return PROFILE.get(name, []) or []


def profile_text_match(text: str, pattern_name: str) -> bool:
    patterns = profile_patterns(pattern_name)
    return bool(patterns) and bool_from_text(text, patterns)


def default_role_label() -> str:
    roles = PROFILE.get('role_families') or []
    return roles[0].title() if roles else 'Vacancy'


def apply_search_profile(path: Optional[str]) -> dict:
    global PROFILE, CANDIDATE_BIO, HH_SEARCH_TEXTS, HABR_SEARCH_TEXTS
    PROFILE = load_search_profile(path)
    CANDIDATE_BIO = PROFILE.get('candidate_bio', '')
    HH_SEARCH_TEXTS = _normalize_string_list(PROFILE.get('hh_search_texts'))
    HABR_SEARCH_TEXTS = _normalize_string_list(PROFILE.get('habr_search_texts'))
    return PROFILE


def env(name: str, default: Optional[str] = None) -> Optional[str]:
    return os.environ.get(name, default)


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def clean_text(value: str) -> str:
    value = html.unescape(value or '')
    value = re.sub(r'<[^>]+>', ' ', value)
    value = re.sub(r'\s+', ' ', value).strip()
    return value


def truncate(value: str, size: int) -> str:
    value = value or ''
    return value if len(value) <= size else value[: size - 1] + '…'


def init_integration_status() -> Dict[str, dict]:
    return {
        'llm': {'state': 'unknown', 'error_category': None, 'message': '', 'fallback_used': False},
        'brave': {'state': 'unknown', 'error_category': None, 'message': '', 'results': 0, 'failures': 0},
        'hh': {'state': 'unknown', 'error_category': None, 'message': '', 'results': 0, 'failures': 0},
        'habr': {'state': 'unknown', 'error_category': None, 'message': '', 'results': 0, 'failures': 0},
        'direct_sources': {'state': 'disabled', 'error_category': None, 'message': '', 'results': 0, 'failures': 0},
        'telegram': {'state': 'disabled', 'error_category': None, 'message': '', 'results': 0},
        'notion': {'state': 'disabled', 'error_category': None, 'message': '', 'created': 0, 'updated': 0, 'failed': 0},
    }


def set_integration_status(status: Dict[str, dict], name: str, **updates) -> None:
    entry = status.setdefault(name, {})
    entry.update(updates)


def classify_external_error(exc: Exception) -> tuple[str, str]:
    if isinstance(exc, urllib.error.HTTPError):
        body = safe_http_error_preview(exc)
        if exc.code in (402, 429):
            return 'quota_exceeded', f'HTTP {exc.code}: {body or exc.reason}'
        if exc.code == 403:
            return 'provider_forbidden', f'HTTP 403: {body or exc.reason}'
        if exc.code == 400:
            return 'bad_request', f'HTTP 400: {body or exc.reason}'
        return 'http_error', f'HTTP {exc.code}: {body or exc.reason}'
    if isinstance(exc, urllib.error.URLError):
        reason = exc.reason
        if isinstance(reason, socket.timeout):
            return 'timeout', str(reason)
        if isinstance(reason, socket.gaierror):
            return 'dns_error', str(reason)
        if isinstance(reason, TimeoutError):
            return 'timeout', str(reason)
        return 'network_error', str(reason)
    if isinstance(exc, socket.timeout):
        return 'timeout', str(exc)
    if isinstance(exc, TimeoutError):
        return 'timeout', str(exc)
    return 'provider_error', str(exc)


def safe_http_error_preview(exc: urllib.error.HTTPError, limit: int = 220) -> str:
    try:
        body = exc.read(limit).decode('utf-8', errors='ignore').strip()
    except Exception:
        body = ''
    return truncate(re.sub(r'\s+', ' ', body), limit) if body else ''


def extract_candidate_urls(text: str) -> List[str]:
    found = []
    found.extend(TG_MARKDOWN_LINK_RE.findall(text or ''))
    found.extend(TG_URL_RE.findall(text or ''))
    clean = []
    seen = set()
    for url in found:
        url = html.unescape((url or '').strip())
        if '](' in url:
            url = url.split('](', 1)[0]
        if ')(' in url:
            url = url.split(')(', 1)[0]
        url = re.sub(r'[\]\)\.,;!]+$', '', url)
        url = re.sub(r'[>\]]+$', '', url)
        if not url.startswith('http'):
            continue
        if url not in seen:
            seen.add(url)
            clean.append(url)
    return clean


def choose_preferred_job_url(urls: List[str], fallback_url: str) -> str:
    if not urls:
        return fallback_url
    priority_patterns = [
        r'ingamejob\.com/job/',
        r'talanto\.work/jobs/',
        r'getmatch\.ru/vacancies/',
        r'geekjob\.ru/vacanc',
        r'grintern\.ru',
        r'fl\.ru/projects/\d+/',
        r'freelancehunt\.com/(?:en/)?project/',
        r'weblancer\.net/freelance/(?:testirovanie-po|testirovanie-saitov)-\d+/',
        r'qajobboard\.com/jobs/',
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
    ]
    for pattern in priority_patterns:
        for url in urls:
            if re.search(pattern, url, re.I):
                return canonicalize_url(url)
    for url in urls:
        if not any(re.search(pattern, url, re.I) for pattern in low_priority_patterns):
            return canonicalize_url(url)
    return canonicalize_url(urls[0] if urls else fallback_url)


def normalize_telegram_source_url(item: dict) -> dict:
    if item.get('source') != 'telegram':
        return item
    text = ' '.join([item.get('title', ''), item.get('description', ''), item.get('page_excerpt', '')])
    urls = extract_candidate_urls(text)
    if not urls:
        return item
    preferred = choose_preferred_job_url(urls, item.get('url', ''))
    if preferred and preferred != item.get('url'):
        normalized = dict(item)
        normalized['url'] = preferred
        return normalized
    return item


def summarize_error_buckets(prefix: str, buckets: Dict[tuple[str, str], int]) -> None:
    for (category, message), count in sorted(buckets.items(), key=lambda item: (-item[1], item[0][0], item[0][1])):
        log(f'[{prefix}] {category} x{count}: {message}')


def canonicalize_url(url: str) -> str:
    if not url:
        return ''
    parsed = urllib.parse.urlsplit(url)
    netloc = parsed.netloc.lower()
    if netloc == 'talento.works' or netloc == 'www.talento.works':
        parsed = parsed._replace(netloc='talanto.work')
    query = urllib.parse.parse_qsl(parsed.query, keep_blank_values=False)
    filtered = [(k, v) for k, v in query if not k.lower().startswith('utm_') and k.lower() not in {'ysclid', 'fbclid', 'gclid'}]
    clean = parsed._replace(fragment='', query=urllib.parse.urlencode(filtered))
    return urllib.parse.urlunsplit(clean)


def extract_json_block(text: str):
    if not text:
        raise ValueError('empty response')
    text = text.strip()
    fence = re.search(r'```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```', text, re.S)
    if fence:
        text = fence.group(1)
    else:
        match = re.search(r'(\{.*\}|\[.*\])', text, re.S)
        if match:
            text = match.group(1)
    return json.loads(text)


def bool_from_text(text: str, needles: List[str]) -> bool:
    lowered = (text or '').lower()
    return any(n in lowered for n in needles)


def split_slug_words(value: str) -> str:
    value = re.sub(r'-\d+$', '', value or '')
    value = re.sub(r'^\d+-', '', value or '')
    value = re.sub(r'[-_]+', ' ', value)
    value = re.sub(r'\s+', ' ', value).strip()
    return clean_text(value)


DIRECT_SOURCE_CONFIG = {
    'ingamejob': {
        'sitemaps': ['https://ingamejob.com/sitemap.xml'],
        'url_pattern': re.compile(r'^https?://(?:www\.)?ingamejob\.com/job/', re.I),
    },
    'talanto': {
        'sitemaps': ['https://talanto.work/sitemap.xml'],
        'url_pattern': re.compile(r'^https?://(?:www\.)?talanto\.work/jobs/', re.I),
    },
    'getmatch': {
        'sitemaps': ['https://getmatch.ru/sitemap.xml'],
        'url_pattern': re.compile(r'^https?://(?:www\.)?getmatch\.ru/vacancies/\d+', re.I),
    },
    'geekjob': {
        'sitemaps': ['https://geekjob.ru/sitemap.xml'],
        'url_pattern': re.compile(r'^https?://(?:www\.)?geekjob\.ru/vacanc', re.I),
    },
    'grintern': {
        'sitemaps': ['https://grintern.ru/sitemap.xml'],
        'url_pattern': re.compile(r'^https?://(?:www\.)?grintern\.ru', re.I),
    },
    'flru': {
        'listing_urls': ['https://www.fl.ru/projects/category/programmirovanie/rabota-qa-testirovshikom/'],
        'url_pattern': re.compile(r'^https?://(?:www\.)?fl\.ru/projects/\d+/.+\.html$', re.I),
    },
    'freelancehunt': {
        'listing_urls': [
            'https://freelancehunt.com/projects/skill/testirovanie-i-qa/57.html',
            'https://freelancehunt.com/en/projects/skill/testing-and/57.html',
        ],
        'url_pattern': re.compile(r'^https?://freelancehunt\.com/(?:en/)?project/.+/\d+\.html$', re.I),
    },
    'weblancer': {
        'listing_urls': [
            'https://www.weblancer.net/freelance/testirovanie-po-29/',
            'https://www.weblancer.net/freelance/testirovanie-saitov-37/',
        ],
        'url_pattern': re.compile(r'^https?://(?:www\.)?weblancer\.net/freelance/(?:testirovanie-po|testirovanie-saitov)-\d+/.+-\d+/?$', re.I),
    },
    'qajobboard': {
        'listing_urls': [
            'https://www.qajobboard.com/remote-jobs',
            'https://www.qajobboard.com/jobs',
        ],
        'url_pattern': re.compile(r'^https?://(?:www\.)?qajobboard\.com/jobs/[a-z0-9-]+$', re.I),
    },
}


def parse_sitemap_document(xml_text: str) -> tuple[List[str], List[dict]]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return [], []
    sitemap_links: List[str] = []
    page_entries: List[dict] = []
    namespace = ''
    if root.tag.startswith('{'):
        namespace = root.tag.split('}', 1)[0] + '}'
    if root.tag.endswith('sitemapindex'):
        for node in root.findall(f'{namespace}sitemap'):
            loc = clean_text(node.findtext(f'{namespace}loc', default=''))
            if loc:
                sitemap_links.append(loc)
        return sitemap_links, []
    for node in root.findall(f'{namespace}url'):
        loc = clean_text(node.findtext(f'{namespace}loc', default=''))
        lastmod = clean_text(node.findtext(f'{namespace}lastmod', default=''))
        if loc:
            page_entries.append({'loc': loc, 'lastmod': lastmod})
    return [], page_entries


def fetch_text_url(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT, 'Accept': 'application/xml,text/xml,text/html;q=0.9,*/*;q=0.8'})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read().decode('utf-8', errors='ignore')


def extract_links_from_html(html_text: str, base_url: str) -> List[str]:
    links = []
    seen = set()
    for match in re.finditer(r'href=["\']([^"\']+)["\']', html_text or '', re.I):
        href = html.unescape(match.group(1).strip())
        if not href or href.startswith(('#', 'mailto:', 'tel:', 'javascript:')):
            continue
        url = urllib.parse.urljoin(base_url, href)
        url = canonicalize_url(url)
        if url and url not in seen:
            seen.add(url)
            links.append(url)
    return links


def collect_listing_urls(listing_urls: List[str]) -> List[dict]:
    entries: List[dict] = []
    for listing_url in listing_urls:
        html_text = fetch_text_url(listing_url)
        for url in extract_links_from_html(html_text, listing_url):
            entries.append({'loc': url, 'lastmod': ''})
    return entries


def collect_sitemap_urls(seed_urls: List[str], limit_sitemaps: int = 12) -> List[dict]:
    queue = list(seed_urls)
    seen_sitemaps = set()
    entries: List[dict] = []
    while queue and len(seen_sitemaps) < limit_sitemaps:
        current = queue.pop(0)
        if current in seen_sitemaps:
            continue
        seen_sitemaps.add(current)
        xml_text = fetch_text_url(current)
        child_sitemaps, page_entries = parse_sitemap_document(xml_text)
        if child_sitemaps:
            for child in child_sitemaps:
                if child not in seen_sitemaps:
                    queue.append(child)
        else:
            entries.extend(page_entries)
    return entries


def title_from_direct_url(url: str) -> str:
    path = urllib.parse.urlsplit(url).path.strip('/')
    if not path:
        return 'QA vacancy'
    slug = path.split('/')[-1]
    slug = split_slug_words(slug)
    return truncate(slug or 'QA vacancy', 180)


def direct_source_relevance(source_name: str, url: str, title: str) -> int:
    text = f'{source_name} {url} {title}'.lower()
    score = 0
    positive_patterns = [
        r'\bqa\b',
        r'quality-assurance',
        r'quality assurance',
        r'\bqc\b',
        r'test',
        r'тест',
        r'manual',
        r'junior',
        r'intern',
        r'trainee',
    ]
    for pattern in positive_patterns:
        if re.search(pattern, text):
            score += 3
    if re.search(r'\bautomation\b|\bsdet\b|\baqa\b', text):
        score -= 2
    if re.search(r'\b(head|lead|principal|director|manager)\b', text):
        score -= 4
    if re.search(r'\b(fullstack|backend|java|c#|kotlin)\b', text):
        score -= 1
    return score


def direct_source_search(source_names: List[str], per_source: int = 30, integration_status: Optional[Dict[str, dict]] = None) -> List[dict]:
    seen: Dict[str, dict] = {}
    error_buckets: Dict[tuple[str, str], int] = {}
    for source_name in source_names:
        config = DIRECT_SOURCE_CONFIG.get(source_name)
        if not config:
            continue
        try:
            sitemap_entries = []
            if config.get('sitemaps'):
                sitemap_entries.extend(collect_sitemap_urls(config['sitemaps']))
            if config.get('listing_urls'):
                sitemap_entries.extend(collect_listing_urls(config['listing_urls']))
            matched = []
            for entry in sitemap_entries:
                loc = canonicalize_url(entry.get('loc', ''))
                if not loc or loc in seen:
                    continue
                if not config['url_pattern'].search(loc):
                    continue
                title = title_from_direct_url(loc)
                matched.append(
                    {
                        'loc': loc,
                        'lastmod': entry.get('lastmod', ''),
                        'title': title,
                        'relevance': direct_source_relevance(source_name, loc, title),
                    }
                )
            matched.sort(key=lambda item: (item.get('relevance', 0), item.get('lastmod', '')), reverse=True)
            for entry in matched[:per_source]:
                loc = entry['loc']
                seen[loc] = {
                    'query': f'direct:{source_name}',
                    'title': entry.get('title') or title_from_direct_url(loc),
                    'url': loc,
                    'description': '',
                    'site_name': source_name,
                    'source': source_name,
                    'location_hint': '',
                    'employer': '',
                }
        except Exception as exc:
            category, message = classify_external_error(exc)
            error_buckets[(category, message)] = error_buckets.get((category, message), 0) + 1
    if error_buckets:
        summarize_error_buckets('direct', error_buckets)
        top_category, top_message = max(error_buckets.items(), key=lambda item: item[1])[0]
        if integration_status is not None:
            set_integration_status(
                integration_status,
                'direct_sources',
                state='degraded' if seen else 'error',
                error_category=top_category,
                message=top_message,
                results=len(seen),
                failures=sum(error_buckets.values()),
            )
    elif integration_status is not None:
        set_integration_status(
            integration_status,
            'direct_sources',
            state='ok',
            error_category=None,
            message='Direct-source sitemap search succeeded',
            results=len(seen),
            failures=0,
        )
    return list(seen.values())


def looks_like_company(value: str) -> bool:
    lowered = (value or '').lower()
    if not lowered:
        return False
    bad_tokens = ['linkedin', 'job', 'jobs', 'remote', 'serbia', 'europe', 'vacancy']
    return not any(token == lowered or token in lowered for token in bad_tokens)


def looks_like_uuidish_title(value: str) -> bool:
    lowered = (value or '').strip().lower()
    if not lowered:
        return False
    compact = lowered.replace(' ', '').replace('-', '')
    return len(compact) >= 24 and bool(re.fullmatch(r'[0-9a-f]+', compact))


def role_has_seniority_mismatch(text: str) -> bool:
    return profile_text_match(text, 'seniority_patterns')


class OpenRouterClient:
    def __init__(self, api_key: Optional[str], model: str, base_url: Optional[str] = None):
        self.api_key = api_key
        self.model = model
        self.base_url = (base_url or 'https://openrouter.ai/api/v1').rstrip('/')

    def available(self) -> bool:
        return bool(self.api_key)

    def chat_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.3, max_tokens: int = 1200):
        if not self.api_key:
            raise RuntimeError('LLM API key missing')
        payload = {
            'model': self.model,
            'messages': [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_prompt},
            ],
            'temperature': temperature,
            'max_tokens': max_tokens,
        }
        req = urllib.request.Request(
            f'{self.base_url}/chat/completions',
            data=json.dumps(payload).encode('utf-8'),
            headers={
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': 'application/json',
                'HTTP-Referer': 'https://openclaw.local',
                'X-Title': 'OpenClaw Job Pipeline',
            },
            method='POST',
        )
        with urllib.request.urlopen(req, timeout=45) as response:
            data = json.loads(response.read().decode('utf-8'))
        if 'choices' not in data or not data['choices']:
            raise KeyError(f"no choices in response: {str(data)[:200]}")
        content = data['choices'][0]['message']['content']
        return extract_json_block(content)


def fallback_queries(limit: int) -> List[str]:
    queries = _normalize_string_list(PROFILE.get('fallback_queries'))
    if not queries:
        roles = PROFILE.get('role_families') or ['job']
        locations = PROFILE.get('locations') or ['remote']
        languages = PROFILE.get('languages') or ['english']
        generated = []
        for role in roles[:6]:
            for location in locations[:3]:
                generated.append(f'{role} {location} site:linkedin.com/jobs/view')
                generated.append(f'{role} {location} site:hh.ru/vacancy')
            if 'russian' in ' '.join(languages).lower():
                generated.append(f'{role} на русском удаленно')
        queries = generated
    unique = []
    seen = set()
    for query in queries:
        lowered = query.lower()
        if lowered not in seen:
            seen.add(lowered)
            unique.append(query)
    return unique[:limit]


def generate_queries(llm: OpenRouterClient, limit: int, integration_status: Optional[Dict[str, dict]] = None) -> List[str]:
    if not llm.available():
        if integration_status is not None:
            set_integration_status(
                integration_status,
                'llm',
                state='disabled',
                error_category='missing_credentials',
                message='LLM API key missing; using fallback queries',
                fallback_used=True,
            )
        return fallback_queries(limit)
    system = 'You generate diverse web search queries for finding jobs. Respond with JSON only.'
    user = f'''Generate {limit} diverse search queries for finding vacancies that match this candidate profile.
Constraints:
- Do NOT stick to one literal job title; explore adjacent role families from the profile.
- Search globally; do not focus on one country unless the profile implies it.
- Prefer remote-compatible roles if the profile includes remote locations.
- Mix English and Russian queries when the profile includes Russian.
- Russian queries may use hh.ru/vacancy, career.habr.com/vacancies, djinni.co as site targets.
- English queries may use linkedin.com/jobs/view, jobs.lever.co, boards.greenhouse.io, ashbyhq.com, wellfound.com/jobs.
- Include freelance/project-task variants only if they match the profile preferences.
- Avoid duplicate phrasing.
Return JSON array of strings only.
Candidate profile: {json.dumps(PROFILE, ensure_ascii=False)}'''
    try:
        data = llm.chat_json(system, user, temperature=0.8, max_tokens=1200)
        queries = [q.strip() for q in data if isinstance(q, str) and q.strip()]
        unique = []
        seen = set()
        for query in queries:
            key = query.lower()
            if key not in seen:
                seen.add(key)
                unique.append(query)
        if unique:
            if integration_status is not None:
                set_integration_status(
                    integration_status,
                    'llm',
                    state='ok',
                    error_category=None,
                    message='LLM query generation succeeded',
                    fallback_used=False,
                )
            return unique[:limit]
    except Exception as exc:
        category, message = classify_external_error(exc)
        log(f'[query-gen] fallback due to LLM error [{category}]: {message}')
        if integration_status is not None:
            set_integration_status(
                integration_status,
                'llm',
                state='degraded',
                error_category=category,
                message=message,
                fallback_used=True,
            )
    return fallback_queries(limit)


def brave_search(api_key: str, query: str, count: int = 8) -> List[dict]:
    url = 'https://api.search.brave.com/res/v1/web/search?' + urllib.parse.urlencode({'q': query, 'count': count})
    req = urllib.request.Request(url, headers={'Accept': 'application/json', 'X-Subscription-Token': api_key, 'User-Agent': USER_AGENT})
    with urllib.request.urlopen(req, timeout=25) as response:
        data = json.loads(response.read().decode('utf-8'))
    results = []
    for item in data.get('web', {}).get('results', []):
        results.append({
            'query': query,
            'title': clean_text(item.get('title', '')),
            'url': canonicalize_url(item.get('url', '')),
            'description': clean_text(item.get('description', '')),
            'site_name': item.get('profile', {}).get('name') or item.get('site_name') or '',
        })
    return results


def likely_specific_job(url: str, title: str, desc: str) -> bool:
    lowered_url = url.lower()
    lowered_text = f'{title} {desc}'.lower()
    generic_url_patterns = [
        r'/search',
        r'/jobs\?',
        r'/vacancies\?',
        r'glassdoor\.com/job/.+-srch_',
        r'themuse\.com/hiring/location/',
        r'upwork\.com/l/',
        r'startup\.jobs/locations/',
        r'remoterocketship\.com/country/',
        r'himalayas\.app/jobs/countries/',
        r'indeed\.com/q-',
        r'linkedin\.com/jobs/[^/]+-jobs',
        r'totaljobs\.com/jobs/',
        r'simplyhired\.com/search',
    ]
    generic_text_markers = [
        'jobs in ',
        'jobs, employment',
        'search thousands of jobs',
        'best freelance',
        'вакансия в архиве',
        'vacancy archived',
        'архив',
        'поиск вакансий',
        'все вакансии',
        'job search',
    ]
    if any(marker in lowered_url for marker in ['google.com', 'yandex.ru', 'duckduckgo.com']):
        return False
    if any(marker in lowered_text for marker in ['курс', 'training', 'bootcamp', 'how to become', 'профессия', 'обучение']):
        return False
    if any(re.search(pattern, lowered_url) for pattern in generic_url_patterns):
        return False
    if any(marker in lowered_text for marker in generic_text_markers):
        return False
    specific_patterns = [
        r'hh\.ru/vacancy/\d+',
        r'linkedin\.com/jobs/view/',
        r'career\.habr\.com/vacancies/\d+',
        r'jobs\.lever\.co/.+/.+',
        r'boards\.greenhouse\.io/.+/.+',
        r'ashbyhq\.com/.+/jobs/.+',
        r'wellfound\.com/jobs/\d+',
        r'ingamejob\.com/job/',
        r'talanto\.work/jobs/[0-9a-f-]+',
        r'getmatch\.ru/vacancies/\d+',
        r'geekjob\.ru/vacanc',
        r'grintern\.ru',
        r'fl\.ru/projects/\d+/.+\.html',
        r'freelancehunt\.com/(?:en/)?project/.+/\d+\.html',
        r'weblancer\.net/freelance/(?:testirovanie-po|testirovanie-saitov)-\d+/.+-\d+/?',
        r'qajobboard\.com/jobs/[a-z0-9-]+',
    ]
    if any(re.search(pattern, lowered_url) for pattern in specific_patterns):
        return True
    if any(marker in lowered_url for marker in ['ingamejob.com/en', 'linkedin.com/posts/', 'telegraph.controller.bot/', 'utm.io/']):
        return False
    if '/vacancies/' in lowered_url and not re.search(r'/vacancies/\d+', lowered_url):
        return False
    if any(marker in lowered_url for marker in ['/search', '/jobs?', '/vacancies?', '/jobs/', '/vacancies/']) and 'view' not in lowered_url and 'vacancy/' not in lowered_url:
        return False
    return bool_from_text(lowered_text, ['qa', 'quality assurance', 'тест', 'manual', 'junior', 'engineer', 'analyst'])


def is_intermediate_job_url(url: str) -> bool:
    lowered_url = (url or '').lower()
    if not lowered_url:
        return True
    relay_patterns = [
        r'linkedin\.com/posts/',
        r'telegra\.ph/',
        r'teletype\.in/',
        r'telegraph\.controller\.bot/',
        r'utm\.io/',
        r'max\.ru/',
        r't\.me/',
    ]
    homepage_patterns = [
        r'^https?://(?:www\.)?valuesvalue\.com/?$',
        r'^https?://(?:www\.)?enchantstartup\.com/?$',
    ]
    return any(re.search(pattern, lowered_url) for pattern in relay_patterns + homepage_patterns)


# Markers that indicate a vacancy page is archived/closed
_ARCHIVED_MARKERS = [
    'вакансия в архиве',
    'vacancy archived',
    'эта вакансия уже не принимает',
    'вакансия закрыта',
    'this job is no longer available',
    'this position has been filled',
    'job listing expired',
    'no longer accepting applications',
]


def fetch_page_excerpt(url: str) -> str:
    """Fetch page and extract meaningful job description text, filtering JS noise."""
    try:
        req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT, 'Accept-Language': 'ru,en;q=0.9'})
        with urllib.request.urlopen(req, timeout=20) as response:
            raw = response.read(200_000).decode('utf-8', errors='ignore')

        # Fast-path: detect archived/closed vacancy before heavy parsing
        raw_lower = raw[:50_000].lower()
        if any(marker in raw_lower for marker in _ARCHIVED_MARKERS):
            return 'ARCHIVED: вакансия в архиве'

        title = ''
        meta = ''
        title_match = re.search(r'<title[^>]*>(.*?)</title>', raw, re.I | re.S)
        if title_match:
            title = clean_text(title_match.group(1))
        meta_match = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']', raw, re.I | re.S)
        if not meta_match:
            meta_match = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\'](.*?)["\']', raw, re.I | re.S)
        if meta_match:
            meta = clean_text(meta_match.group(1))

        # Try to extract main content block (job description containers)
        body_text = ''
        content_patterns = [
            r'<div[^>]+(?:class|id)=["\'][^"\']*(?:vacancy-description|job-description|description|vacancy__description|bloko-text)[^"\']*["\'][^>]*>(.*?)</div>',
            r'<section[^>]+(?:class|id)=["\'][^"\']*(?:description|job-desc)[^"\']*["\'][^>]*>(.*?)</section>',
            r'<article[^>]*>(.*?)</article>',
        ]
        for pattern in content_patterns:
            match = re.search(pattern, raw, re.I | re.S)
            if match:
                body_text = clean_text(match.group(1))
                if len(body_text) > 200:
                    break

        if not body_text:
            # Strip scripts and styles before cleaning
            stripped = re.sub(r'<script[^>]*>.*?</script>', ' ', raw, flags=re.I | re.S)
            stripped = re.sub(r'<style[^>]*>.*?</style>', ' ', stripped, flags=re.I | re.S)
            body_text = clean_text(stripped)

        parts = [p for p in [title, meta, body_text] if p]
        return truncate(' | '.join(parts), 5000)
    except Exception:
        return ''


def source_from_url(url: str) -> str:
    host = urllib.parse.urlsplit(url).netloc.lower()
    if host in {'t.me', 'telegram.me'}:
        return 'telegram'
    if 'hh.ru' in host:
        return 'hh.ru'
    if 'linkedin.com' in host:
        return 'linkedin'
    if 'habr' in host:
        return 'habr'
    if 'ingamejob.com' in host:
        return 'ingamejob'
    if 'talanto.work' in host or 'talento.works' in host:
        return 'talanto'
    if 'getmatch.ru' in host:
        return 'getmatch'
    if 'geekjob.ru' in host:
        return 'geekjob'
    if 'grintern.ru' in host:
        return 'grintern'
    if 'fl.ru' in host:
        return 'flru'
    if 'freelancehunt.com' in host:
        return 'freelancehunt'
    if 'weblancer.net' in host:
        return 'weblancer'
    if 'qajobboard.com' in host:
        return 'qajobboard'
    if 'max.ru' in host:
        return 'max'
    return 'other'


def parse_telegram_company_role(item: dict) -> tuple[str, str]:
    text = ' '.join(
        [
            item.get('title', ''),
            item.get('description', ''),
            item.get('page_excerpt', ''),
        ]
    )
    parse_text = re.sub(r'[*_`]+', '', text)
    parse_text = re.sub(r'#[\wа-яА-Я_+-]+', ' ', parse_text)
    employer = clean_text(item.get('employer', ''))

    role_patterns = [
        re.compile(r'\b(?:позиция|роль|role)\b\s*[:\-—]?\s*([^\n]{3,180})', re.I),
        re.compile(r'\bвакансия\b\s*[:\-—]?\s*([^\n]{3,180})', re.I),
        re.compile(r'ищ[её]м\s+([^\n]{3,120})', re.I),
        re.compile(r'позиция\s+([^\n]{3,120})', re.I),
        re.compile(r'^\*{0,2}([^*\n]{3,120}?QA[^*\n]{0,120})\*{0,2}\s+в\s+компан', re.I | re.M),
        re.compile(r'^\s*([^\n]{3,140}?(?:qa|qc|tester|test engineer|quality assurance)[^\n]{0,140})\s*$', re.I | re.M),
    ]
    company_patterns = [
        re.compile(r'(?:компания|company|работодатель)\s*[:\-—]?\s*([^\n]{2,120})', re.I),
    ]

    role = ''
    company = employer

    for pattern in role_patterns:
        match = pattern.search(parse_text)
        if match:
            role = clean_text(match.group(1))
            break
    for pattern in company_patterns:
        match = pattern.search(parse_text)
        if match:
            company = clean_text(match.group(1))
            break

    if not role:
        lines = [clean_text(line) for line in (item.get('page_excerpt', '') or item.get('description', '') or '').split('\n') if clean_text(line)]
        if lines:
            role = lines[0]

    title = clean_text(item.get('title', ''))
    if not role and title:
        title_match = re.search(r'([A-Za-zА-Яа-я0-9+/#().,\-\s]{3,120}QA[A-Za-zА-Яа-я0-9+/#().,\-\s]{0,120})', title, re.I)
        if title_match:
            role = clean_text(title_match.group(1))

    if not company and title:
        company_match = re.search(r'в\s+компан(?:ию|ии)\s+([A-Za-zА-Яа-я0-9«»"().,&\-\s]{2,80})', title, re.I)
        if company_match:
            company = clean_text(company_match.group(1))

    role = re.sub(r'#[\wа-яА-Я_+-]+', ' ', role)
    role = re.sub(r'[🚀💙✅📩📞🐦‍⬛]+', ' ', role)
    role = re.sub(r'^\*{0,2}', '', role)
    role = re.sub(r'\*{0,2}$', '', role)
    role = re.sub(r'\b(?:fulltime|remote|удаленка|работа|вакансия|офис|мск|рф|полнаязанятость)\b', ' ', role, flags=re.I)
    role = re.split(
        r'\b(?:компания|company|локация|location|формат(?:\s+работы)?|experience level|job type|salary|занятость|зарплата|условия|требования|обязанности)\b\s*[:\-—]?',
        role,
        maxsplit=1,
        flags=re.I,
    )[0]
    if 'http://' in role.lower() or 'https://' in role.lower() or 'больше вакансий' in role.lower():
        role = ''
    role = re.sub(r'\bв\s+компан(?:ию|ии)\b.*$', '', role, flags=re.I)
    role = role.strip(' -*:|')
    role = clean_text(role)
    if not role or len(role) < 3:
        role = clean_text(title)
    role = re.sub(r'[*_`]+', '', role)
    role = clean_text(role)

    company = clean_text(company)
    company = re.sub(r'^[*\s#]+', '', company)
    company = re.sub(r'[#*_`]+', '', company)
    company = re.split(
        r'\b(?:локация|location|формат(?:\s+работы)?|занятость|полная\s+занятость|проектная\s+занятость|part[\s-]?time|full[\s-]?time|вакансия|позиция|зарплата|salary|зп|experience level|job type|условия|требования|обязанности|контакты)\b\s*[:\-—]?',
        company,
        maxsplit=1,
        flags=re.I,
    )[0]
    company = re.sub(r'\b(?:is hiring|hiring now|находится в поисках)\b.*$', '', company, flags=re.I)
    company = company.strip(' -*:|')
    company = clean_text(company)

    if company and role and company.lower() in role.lower():
        role = role.replace(company, '').strip(' -—:')
        role = clean_text(role)

    return truncate(company or 'Telegram', 120), truncate(role or 'QA vacancy', 180)


def infer_company_role(item: dict) -> tuple[str, str]:
    title = item.get('title', '') or ''
    site_name = item.get('site_name', '') or ''
    url = item.get('url', '') or ''
    page_excerpt = item.get('page_excerpt', '') or ''
    if item.get('source') == 'telegram' or 't.me/' in url:
        tg_company, tg_role = parse_telegram_company_role(item)
        if tg_company or tg_role:
            return tg_company, tg_role

    # Use explicit employer field (populated by hh_search from native API)
    if item.get('employer'):
        employer = clean_text(item['employer'])
        # Title from hh native API is formatted as "employer — role" or just role
        if ' — ' in title:
            _, role_part = title.split(' — ', 1)
            return truncate(employer, 120), truncate(clean_text(role_part), 180)
        return truncate(employer, 120), truncate(title, 180)

    patterns = [
        re.compile(r'^(?P<company>.+?)\s+hiring\s+(?P<role>.+?)\s+in\s+.+?\|\s+LinkedIn$', re.I),
        re.compile(r'^(?P<company>.+?)\s+hiring\s+(?P<role>.+?)\s+in\s+.+$', re.I),
        re.compile(r'^(?P<role>.+?)\s+at\s+(?P<company>.+?)\s*\|\s+LinkedIn$', re.I),
        re.compile(r'^Job Application for\s+(?P<role>.+?)\s+at\s+(?P<company>.+)$', re.I),
        re.compile(r'^Вакансия «(?P<role>.+?)».*?компании «(?P<company>.+?)»', re.I),
        # Habr Career format: "Role — Company"
        re.compile(r'^(?P<role>.+?)\s+—\s+(?P<company>.+)$'),
    ]
    for pattern in patterns:
        match = pattern.search(title)
        if match:
            company = clean_text(match.groupdict().get('company', ''))
            role = clean_text(match.groupdict().get('role', ''))
            if company and role:
                return truncate(company, 120), truncate(role, 180)

    excerpt_patterns = [
        re.compile(r'^(?P<role>.+?)\s+[—-]\s+(?P<company>.+?)\s+\|\s+Talanto\b', re.I),
        re.compile(r'^(?P<role>.+?)\s+[—-]\s+(?P<company>.+?)\s+\|\s+Getmatch\b', re.I),
        re.compile(r'^(?P<role>.+?)\s+[—-]\s+(?P<company>.+?)\s+\|\s+GeekJob\b', re.I),
        re.compile(r'^Вакансия\s+(?P<role>.+?),\s+работа\s+в\s+(?P<company>.+?)(?:,| —|\|)', re.I),
        re.compile(r'^(?P<role>.+?)\s+в\s+(?P<company>.+?)\s+[—-]\s+Getmatch\b', re.I),
    ]
    if page_excerpt and (looks_like_uuidish_title(title) or item.get('source') in {'talanto', 'getmatch', 'geekjob'}):
        excerpt_head = clean_text(page_excerpt[:300])
        for pattern in excerpt_patterns:
            match = pattern.search(excerpt_head)
            if match:
                company = clean_text(match.groupdict().get('company', ''))
                role = clean_text(match.groupdict().get('role', ''))
                if company and role:
                    return truncate(company, 120), truncate(role, 180)

    slug = urllib.parse.urlsplit(url).path.strip('/').split('/')[-1]
    if '-at-' in slug:
        role_slug, company_slug = slug.rsplit('-at-', 1)
        role = split_slug_words(role_slug)
        company = split_slug_words(company_slug)
        if role and company and looks_like_company(company):
            return truncate(company.title(), 120), truncate(role.title(), 180)

    if title and ' - ' in title and site_name:
        left, right = [clean_text(part) for part in title.split(' - ', 1)]
        if left and right and looks_like_company(left):
            return truncate(left, 120), truncate(right, 180)

    if title and ' - ' in title:
        left, right = [clean_text(part) for part in title.split(' - ', 1)]
        if left and right and looks_like_company(left) and any(re.search(pattern, right.lower()) for pattern in profile_patterns('required_patterns')):
            return truncate(left, 120), truncate(right, 180)

    host = urllib.parse.urlsplit(url).netloc.lower()
    company = site_name or host or 'Unknown company'
    role = title or default_role_label()
    return truncate(company, 120), truncate(role, 180)


def is_direct_source_qa_candidate(item: dict) -> bool:
    source = (item.get('source') or '').lower()
    scoped_sources = {s.lower() for s in PROFILE.get('direct_source_scoped_sources', [])}
    if source not in scoped_sources:
        return True
    company, role = infer_company_role(item)
    preview = ' '.join(
        [
            (item.get('title', '') or '')[:180],
            (role or '')[:180],
            (item.get('page_excerpt', '') or '')[:400],
        ]
    ).lower()
    positive_patterns = profile_patterns('direct_source_positive_patterns')
    return any(re.search(pattern, preview) for pattern in positive_patterns)


def llm_analyze(llm: OpenRouterClient, item: dict, integration_status: Optional[Dict[str, dict]] = None) -> Optional[dict]:
    if not llm.available():
        return None
    system = 'You are a rigorous job analyst and career assistant. Respond with valid JSON only. No markdown, no prose outside JSON.'
    user = f'''Analyse this vacancy deeply and write a personalised cover letter in the preferred profile language.

=== CANDIDATE BACKGROUND ===
{CANDIDATE_BIO}

=== VACANCY DATA ===
Source: {item.get('source', '')}
Search query: {item['query']}
Title: {item['title']}
Description: {item['description']}
URL: {item['url']}
Full page text: {item['page_excerpt']}

=== TASK ===
Return JSON with these keys:
{{
  "is_actual_job": true/false,
  "company": string,
  "role": string,
  "location": string,
  "remote": true/false,
  "russian_language": true/false,
  "manual_qa": true/false,
  "automation_only": true/false,
  "seniority": "intern"|"junior"|"junior-mid"|"mid"|"senior"|"lead"|"unknown",
  "fit": "good fit"|"possible fit"|"bad fit",
  "match_score": integer 0..100,
  "summary": string,
  "strengths": [string, ...],
  "risks": [string, ...],
  "missing_requirements": [string, ...],
  "tailored_hooks": [string, ...],
  "apply_recommendation": "apply"|"maybe_apply"|"skip",
  "notes": string,
  "cover_letter": string
}}

=== RULES ===
Scoring and analysis:
- Think like a strict recruiter + hiring manager evaluating fit against the candidate profile.
- Reward tasks, responsibilities, and stack signals that match the profile preferences.
- Reward remote/project/freelance-friendly work if it matches the profile.
- Penalize roles that strongly match the profile avoid-list, seniority mismatch, or irrelevant job families.
- If the source is freelance/project based, evaluate whether the task is realistic for the candidate as a first QA contract.
- <=20 if not a specific vacancy page (search results, category pages, freelancer lists).
- `summary` must be 1-2 sentences, factual.
- `strengths`, `risks`, `missing_requirements`, `tailored_hooks` should each contain 1-4 concise items.
- `tailored_hooks` must mention real candidate signals that should be used in the letter.
- `notes` should be a dense recruiter-style assessment in Russian, 4-8 short sentences.

Cover letter rules (CRITICAL):
- Write in the profile-preferred language, 5-8 sentences, professional and specific.
- Sign as "{PROFILE.get('letter_signature', 'Кандидат')}" (first name only if provided that way).
- Start with "Здравствуйте!" and immediately reference the exact role/project and company/client if known.
- MUST connect at least 2 concrete vacancy requirements/tasks to the candidate's real experience.
- Mention the most relevant true experience from the candidate background when applicable.
- For freelance/project work, sound concise and execution-oriented: show that the candidate can quickly test, document defects, and hand over clear findings.
- Avoid generic motivation fluff. No invented experience. No exaggerated seniority.
- End with: "Буду рад обсудить подробнее. С уважением, {PROFILE.get('letter_signature', 'Кандидат')}"
- If the vacancy is not actual (is_actual_job=false), write empty string for cover_letter.
'''
    try:
        data = llm.chat_json(system, user, temperature=0.2, max_tokens=1800)
        if isinstance(data, dict):
            if integration_status is not None and integration_status.get('llm', {}).get('state') in ('unknown', 'disabled'):
                set_integration_status(
                    integration_status,
                    'llm',
                    state='ok',
                    error_category=None,
                    message='LLM analysis succeeded',
                    fallback_used=False,
                )
            return data
    except Exception as exc:
        category, message = classify_external_error(exc)
        log(f'[analysis] fallback for {item.get("url")} [{category}]: {message}')
        if integration_status is not None:
            current = integration_status.get('llm', {})
            if current.get('state') != 'degraded':
                set_integration_status(
                    integration_status,
                    'llm',
                    state='degraded',
                    error_category=category,
                    message=message,
                    fallback_used=True,
                )
    return None


def _coerce_string_list(value) -> List[str]:
    if not isinstance(value, list):
        return []
    result = []
    for item in value:
        text = clean_text(str(item))
        if text:
            result.append(truncate(text, 220))
    return result[:4]


def extract_vacancy_signals(item: dict, limit: int = 5) -> List[str]:
    text = '\n'.join(
        [
            item.get('title', '') or '',
            item.get('description', '') or '',
            item.get('page_excerpt', '') or '',
        ]
    )
    text = clean_text(text)
    if not text:
        return []
    patterns = [
        r'(api[-\s]?тест\w+[^.]{0,120})',
        r'(postman[^.]{0,120})',
        r'(rest api[^.]{0,120})',
        r'(ручн\w+\s+тест\w+[^.]{0,120})',
        r'(функциональн\w+\s+тест\w+[^.]{0,120})',
        r'(регрес\w+\s+тест\w+[^.]{0,120})',
        r'(bug[-\s]?report[^.]{0,120})',
        r'(баг[-\s]?репорт[^.]{0,120})',
        r'(чек[-\s]?лист[^.]{0,120})',
        r'(test case[^.]{0,120})',
        r'(acceptance criteria[^.]{0,120})',
        r'(telegram[-\s]?бот[^.]{0,120})',
        r'(ios[^.]{0,120})',
        r'(android[^.]{0,120})',
        r'(web[-\s]?приложен\w+[^.]{0,120})',
        r'(мобил\w+\s+приложен\w+[^.]{0,120})',
        r'(ui/?ux[^.]{0,120})',
        r'(sql[^.]{0,120})',
        r'(jira[^.]{0,120})',
        r'(тест[-\s]?кей\w+[^.]{0,120})',
    ]
    seen = set()
    signals = []
    lowered = text.lower()
    for pattern in patterns:
        for match in re.finditer(pattern, lowered, re.I):
            signal = clean_text(match.group(1))
            if signal and signal not in seen:
                seen.add(signal)
                signals.append(signal)
                if len(signals) >= limit:
                    return signals
    return signals


def letter_looks_specific(letter: str, company: str, role: str, signals: List[str]) -> bool:
    text = clean_text(letter).lower()
    if not text or len(text) < 140:
        return False
    anchored = False
    for anchor in [company, role]:
        anchor = clean_text(anchor).lower()
        if anchor and anchor in text:
            anchored = True
            break
    if not anchored:
        return False
    signal_hits = 0
    for signal in signals[:3]:
        token = clean_text(signal).lower()
        if token and token in text:
            signal_hits += 1
    experience_hits = sum(
        1
        for marker in ['instashop.kz', 'uat', 'postman', 'api', 'acceptance criteria', 'тест-кейс', 'чек-лист']
        if marker in text
    )
    return signal_hits >= 1 and experience_hits >= 1


def _compose_llm_notes(analysis: dict, fallback_company: str, fallback_role: str) -> str:
    company = clean_text(analysis.get('company') or fallback_company)
    role = clean_text(analysis.get('role') or fallback_role)
    summary = clean_text(analysis.get('summary', ''))
    notes = clean_text(analysis.get('notes', ''))
    strengths = _coerce_string_list(analysis.get('strengths'))
    risks = _coerce_string_list(analysis.get('risks'))
    missing = _coerce_string_list(analysis.get('missing_requirements'))
    hooks = _coerce_string_list(analysis.get('tailored_hooks'))
    seniority = clean_text(analysis.get('seniority', 'unknown'))
    recommendation = clean_text(analysis.get('apply_recommendation', ''))

    parts = []
    if summary:
        parts.append(summary)
    if company or role:
        label = f'Компания: {company or "не указана"}. Роль: {role or "не указана"}.'
        parts.append(label)
    if seniority and seniority != 'unknown':
        parts.append(f'Уровень роли: {seniority}.')
    if strengths:
        parts.append('Сильные совпадения: ' + '; '.join(strengths) + '.')
    if risks:
        parts.append('Риски: ' + '; '.join(risks) + '.')
    if missing:
        parts.append('Чего может не хватать: ' + '; '.join(missing) + '.')
    if hooks:
        parts.append('Что обязательно подсветить в отклике: ' + '; '.join(hooks) + '.')
    if recommendation:
        mapping = {'apply': 'Рекомендация: откликаться.', 'maybe_apply': 'Рекомендация: можно откликаться выборочно.', 'skip': 'Рекомендация: пропустить.'}
        parts.append(mapping.get(recommendation, f'Рекомендация: {recommendation}.'))
    if notes:
        parts.append(notes)
    return truncate(' '.join(parts), 1800)


def russian_source_priority(source: str) -> int:
    source = (source or '').lower()
    priority_map = {str(k).lower(): int(v) for k, v in (PROFILE.get('source_priority') or {}).items()}
    return priority_map.get(source, 0)


def apply_language_priority(merged: dict) -> dict:
    score = int(merged.get('match_score') or 0)
    text = ' '.join(
        [
            merged.get('title', ''),
            merged.get('description', ''),
            merged.get('page_excerpt', ''),
            merged.get('notes', ''),
        ]
    ).lower()
    russian_signal = bool(merged.get('russian_language')) or bool_from_text(
        text,
        ['рус', 'russian speaking', 'на русском', 'русскоязыч', 'cyrillic', 'кирилл'],
    )
    source_bonus = russian_source_priority(merged.get('source', ''))
    if russian_signal:
        score += 10
    score += source_bonus
    merged['russian_language'] = russian_signal
    merged['match_score'] = max(0, min(100, score))
    if merged['match_score'] >= 75:
        merged['fit'] = 'good fit'
    elif merged['match_score'] >= 50:
        merged['fit'] = 'possible fit'
    else:
        merged['fit'] = 'bad fit'
    return merged


def _heuristic_cover_letter(company: str, role: str, text_lower: str) -> str:
    """Персонализированное письмо без LLM — использует данные вакансии и профиль кандидата."""
    company_str = f' в {company}' if company and company.lower() not in ('telegram', 'unknown', '') else ''
    role_str = role if role and role.lower() not in ('unknown', '', 'вакансия') else default_role_label()
    signature = PROFILE.get('letter_signature', 'Кандидат')

    parts = [f'Здравствуйте! Меня заинтересовала вакансия {role_str}{company_str}.']
    bio = PROFILE.get('candidate_bio', '')
    bio_sentences = [clean_text(line.strip('- ')) for line in bio.splitlines() if line.strip()]
    matched = []
    for sentence in bio_sentences:
        lower_sentence = sentence.lower()
        if len(sentence) < 35:
            continue
        if bool_from_text(text_lower, ['api', 'integration', 'rest', 'postman', 'backend']) and bool_from_text(lower_sentence, ['api', 'postman', 'интеграц', 'rest']):
            matched.append(sentence)
        elif bool_from_text(text_lower, ['uat', 'acceptance', 'functional', 'функциональн', 'приёмочн']) and bool_from_text(lower_sentence, ['uat', 'приёмочн', 'функциональн', 'acceptance']):
            matched.append(sentence)
        elif any(pref.lower() in text_lower for pref in PROFILE.get('preferences', [])) and any(pref.lower() in lower_sentence for pref in PROFILE.get('preferences', [])):
            matched.append(sentence)
        if len(matched) >= 2:
            break
    if not matched:
        matched = bio_sentences[:2]
    parts.extend(matched[:2])
    parts.append(f'Буду рад обсудить подробнее. С уважением, {signature}')
    return ' '.join(parts)


def llm_cover_letter(
    llm: OpenRouterClient,
    item: dict,
    analysis: dict,
    integration_status: Optional[Dict[str, dict]] = None,
) -> Optional[str]:
    if not llm.available():
        return None
    company = clean_text(analysis.get('company') or '')
    role = clean_text(analysis.get('role') or '')
    if not analysis.get('is_actual_job'):
        return ''
    signals = extract_vacancy_signals(item)
    hooks = _coerce_string_list(analysis.get('tailored_hooks'))
    source = item.get('source', '')
    system = 'You write short, concrete cover letters tailored to the candidate profile. Return JSON only.'
    user = f'''Write a highly specific cover letter for this vacancy.

=== CANDIDATE BACKGROUND ===
{CANDIDATE_BIO}

=== VACANCY ===
Source: {source}
Company: {company}
Role: {role}
Title: {item.get('title', '')}
Description: {item.get('description', '')}
Page text: {item.get('page_excerpt', '')}
Extracted vacancy signals: {json.dumps(signals, ensure_ascii=False)}
Tailored hooks from analysis: {json.dumps(hooks, ensure_ascii=False)}

=== OUTPUT ===
Return JSON:
{{
  "cover_letter": string
}}

=== RULES ===
- Write in the preferred profile language, 5-7 sentences.
- First sentence must mention the exact role or project and company/client if known.
- Mention at least 2 concrete vacancy signals from the extracted list.
- Mention only true candidate experience from the background.
- For freelance/project work, sound practical and execution-focused.
- Avoid generic phrases like "мне подходит эта вакансия" without specifics.
- Avoid repeating the same sentence template as other generic QA letters.
- End exactly with: "Буду рад обсудить подробнее. С уважением, {PROFILE.get('letter_signature', 'Кандидат')}"
'''
    try:
        data = llm.chat_json(system, user, temperature=0.35, max_tokens=900)
        if isinstance(data, dict):
            letter = clean_text(data.get('cover_letter', ''))
            if letter and letter_looks_specific(letter, company, role, signals):
                return truncate(letter, 1800)
    except Exception as exc:
        category, message = classify_external_error(exc)
        log(f'[cover-letter] fallback for {item.get("url")} [{category}]: {message}')
        if integration_status is not None:
            current = integration_status.get('llm', {})
            if current.get('state') != 'degraded':
                set_integration_status(
                    integration_status,
                    'llm',
                    state='degraded',
                    error_category=category,
                    message=message,
                    fallback_used=True,
                )
    return None


def heuristic_analysis(item: dict) -> dict:
    page_excerpt = item.get('page_excerpt', '') or ''
    text = ' '.join([item.get('title', ''), item.get('description', ''), page_excerpt]).lower()
    is_telegram = item.get('source') == 'telegram' or source_from_url(item.get('url', '')) == 'telegram'
    is_archived = page_excerpt.startswith('ARCHIVED:') or bool_from_text(text, ['архив', 'archived', 'vacancy archived', 'вакансия в архиве', 'this job is no longer'])
    score = 0 if is_archived else 45
    if not is_archived:
        if bool_from_text(text, ['junior', 'entry', 'trainee', 'intern', 'начина', 'jun']):
            score += 20
        if is_telegram and bool_from_text(text, ['наставнич', 'поддержка на старте', 'без опыта', 'старт']):
            score += 15
        if profile_text_match(text, 'core_positive_patterns'):
            score += 15
        if profile_text_match(text, 'secondary_positive_patterns'):
            score += 10
        if profile_text_match(text, 'integration_positive_patterns'):
            score += 10
        if profile_text_match(text, 'remote_patterns'):
            score += 10
        if profile_text_match(text, 'language_patterns'):
            score += 8
        if profile_text_match(text, 'exclude_patterns'):
            score -= 20
        if profile_text_match(text, 'automation_negative_patterns'):
            score -= 10
        if bool_from_text(text, ['internship', 'стажировк', 'intern']) and profile_text_match(text, 'automation_intern_negative_patterns'):
            score -= 25
        if role_has_seniority_mismatch(text):
            score -= 25
        if bool_from_text(text, ['senior']) and bool_from_text(text, ['automation', 'aqa', 'sdet', 'playwright', 'jest']):
            score -= 20
        if not likely_specific_job(item['url'], item['title'], item['description']):
            score -= 55
    score = max(0, min(100, score))
    company, role = infer_company_role(item)
    return {
        'is_actual_job': not is_archived and likely_specific_job(item['url'], item['title'], item['description']),
        'company': company,
        'role': role,
        'location': 'Remote' if bool_from_text(text, ['remote', 'удален']) else '',
        'remote': bool_from_text(text, ['remote', 'удален']),
        'russian_language': bool_from_text(text, ['рус', 'russian']),
        'manual_qa': profile_text_match(text, 'core_positive_patterns'),
        'automation_only': profile_text_match(text, 'automation_negative_patterns') and not profile_text_match(text, 'core_positive_patterns'),
        'fit': 'good fit' if score >= 75 else ('possible fit' if score >= 50 else 'bad fit'),
        'match_score': score,
        'notes': truncate(f'Heuristic analysis. Query={item["query"]}. Source={source_from_url(item["url"])}.', 900),
        'cover_letter': truncate(_heuristic_cover_letter(company, role, text), 1500),
    }


def should_keep_job(job: dict) -> bool:
    source = (job.get('source') or '').lower()
    text = ' '.join(
        [
            job.get('title', ''),
            job.get('role', ''),
            job.get('description', ''),
            job.get('page_excerpt', ''),
            job.get('notes', ''),
        ]
    ).lower()
    if source in {s.lower() for s in PROFILE.get('direct_source_scoped_sources', [])}:
        relevance_head = ' '.join(
            [
                (job.get('title', '') or '')[:180],
                (job.get('role', '') or '')[:180],
                (job.get('description', '') or '')[:180],
            ]
        ).lower()
    else:
        relevance_head = ' '.join(
            [
                (job.get('title', '') or '')[:180],
                (job.get('role', '') or '')[:180],
                (job.get('description', '') or '')[:260],
                (job.get('page_excerpt', '') or '')[:450],
            ]
        ).lower()
    qa_patterns = profile_patterns('required_patterns')
    if not job.get('is_actual_job'):
        return False
    if not any(re.search(pattern, relevance_head) for pattern in qa_patterns):
        return False
    if role_has_seniority_mismatch(text):
        return False
    if profile_text_match(text, 'hard_exclude_patterns'):
        return False
    if bool_from_text(text, ['senior', 'lead', 'principal', 'staff']) and profile_text_match(text, 'automation_negative_patterns'):
        return False
    if profile_text_match(text, 'automation_negative_patterns') and not profile_text_match(text, 'core_positive_patterns'):
        return False
    if bool_from_text(text, ['internship', 'стажировк', 'intern']) and profile_text_match(text, 'automation_intern_negative_patterns'):
        return False
    return True


def analyze_item(item: dict, llm: OpenRouterClient, integration_status: Optional[Dict[str, dict]] = None) -> dict:
    llm_result = llm_analyze(llm, item, integration_status=integration_status)
    analysis = llm_result or heuristic_analysis(item)
    merged = dict(item)
    merged.update(analysis)
    merged['source'] = item.get('source') or source_from_url(item['url'])
    merged['date_found'] = dt.date.today().isoformat()
    merged['analysis_source'] = 'llm' if llm_result else 'heuristic'
    fallback_company, fallback_role = infer_company_role(item)
    merged['company'] = truncate(merged.get('company') or fallback_company, 120)
    merged['role'] = truncate(merged.get('role') or fallback_role, 180)
    if llm_result:
        merged['notes'] = _compose_llm_notes(merged, fallback_company, fallback_role)
    else:
        merged['notes'] = truncate(merged.get('notes') or '', 1800)
    if llm_result:
        better_letter = llm_cover_letter(llm, item, merged, integration_status=integration_status)
        if better_letter:
            merged['cover_letter'] = better_letter
    if not merged.get('cover_letter') and merged.get('is_actual_job'):
        text_lower = ' '.join([item.get('title', ''), item.get('description', ''), item.get('page_excerpt', '')]).lower()
        merged['cover_letter'] = _heuristic_cover_letter(merged['company'], merged['role'], text_lower)
    merged['cover_letter'] = truncate(merged.get('cover_letter') or '', 1800)
    return apply_language_priority(merged)


class NotionClient:
    def __init__(self, api_key: str, data_source_id: str, database_id: str):
        self.api_key = api_key
        self.data_source_id = data_source_id
        self.database_id = database_id

    def _request(self, method: str, path: str, payload: Optional[dict] = None):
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

    def query_all_pages(self) -> List[dict]:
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

    def get_database_schema(self) -> Dict[str, dict]:
        data = self._request('GET', f'databases/{self.database_id}')
        return data.get('properties', {}) or {}

    def create_page(self, properties: dict) -> dict:
        payload = {'parent': {'database_id': self.database_id}, 'properties': properties}
        return self._request('POST', 'pages', payload)

    def update_page(self, page_id: str, properties: dict) -> dict:
        return self._request('PATCH', f'pages/{page_id}', {'properties': properties})


def notion_title(content: str) -> dict:
    return {'title': [{'type': 'text', 'text': {'content': truncate(content, 200)}}]}


def notion_rich_text(content: str) -> dict:
    return {'rich_text': [{'type': 'text', 'text': {'content': truncate(content, 1900)}}]} if content else {'rich_text': []}


def notion_select(name: Optional[str]) -> dict:
    return {'select': {'name': name}} if name else {'select': None}


def notion_date(value: Optional[str]) -> dict:
    return {'date': {'start': value}} if value else {'date': None}


def validate_notion_properties(properties: dict, create: bool, allowed_names: Optional[set[str]] = None) -> dict:
    filtered = {}
    for name, value in properties.items():
        if allowed_names is not None and name not in allowed_names:
            continue
        if name in NOTION_REQUIRED_FIELDS and not value:
            continue
        if name == 'Company':
            title_items = value.get('title', []) if isinstance(value, dict) else []
            if not title_items:
                continue
        if name in {'Role', 'Cover Letter', 'Notes', 'Location', 'Apply Error'} and isinstance(value, dict):
            items = value.get('rich_text', [])
            if items:
                items[0]['text']['content'] = truncate(items[0]['text']['content'], 1900)
        filtered[name] = value

    if create:
        missing = [field for field in NOTION_REQUIRED_FIELDS if field not in filtered]
        if missing:
            raise ValueError(f'Missing required Notion fields: {", ".join(sorted(missing))}')
    return filtered


def build_properties(
    job: dict,
    create: bool,
    supported_properties: Optional[set[str]] = None,
    allow_auto_apply: bool = True,
) -> dict:
    props = {
        'Company': notion_title(job['company']),
        'Role': notion_rich_text(job['role']),
        'URL': {'url': job['url']},
        'Source': notion_select(job.get('source') or 'other'),
        'Match Score': {'number': int(job.get('match_score') or 0)},
        'Fit': notion_select(job.get('fit') or 'possible fit'),
        'Cover Letter': notion_rich_text(job.get('cover_letter') or ''),
        'Notes': notion_rich_text(job.get('notes') or ''),
        'Location': notion_rich_text(job.get('location') or ''),
        'Remote': {'checkbox': bool(job.get('remote'))},
        'Russian Language': {'checkbox': bool(job.get('russian_language'))},
        'Date Found': notion_date(job.get('date_found')),
    }
    if create:
        props.update({
            'Status': notion_select('new'),
            'Resume Version': notion_select('v1-main'),
            'Applied?': {'checkbox': False},
            'Rejected?': {'checkbox': False},
            'Interview?': {'checkbox': False},
            'Offer?': {'checkbox': False},
            'Got Reply?': {'checkbox': False},
            'Follow-up Date': notion_date(None),
        })
        # Auto-responder fields: only included after the user adds these columns in Notion UI.
        # Enable by setting JOB_PIPELINE_AUTO_APPLY_ENABLED=1 in .env
        auto_apply_enabled = os.environ.get('JOB_PIPELINE_AUTO_APPLY_ENABLED') == '1'
        auto_apply_supported = allow_auto_apply and (supported_properties is None or NOTION_AUTO_APPLY_FIELDS.issubset(supported_properties))
        if auto_apply_enabled and auto_apply_supported:
            auto_apply = int(job.get('match_score') or 0) >= 70
            props.update({
                'Auto-apply': {'checkbox': auto_apply},
                'Apply Status': notion_select('pending'),
                'Apply Channel': notion_select(None),
                'Apply Error': notion_rich_text(''),
                'Applied At': notion_date(None),
            })
    return validate_notion_properties(props, create=create, allowed_names=supported_properties)


def existing_urls(pages: List[dict]) -> Dict[str, dict]:
    mapping = {}
    for page in pages:
        props = page.get('properties', {})
        url = canonicalize_url(((props.get('URL') or {}).get('url')) or '')
        if url and url not in mapping:
            mapping[url] = page
    return mapping


HH_SEARCH_TEXTS = _normalize_string_list(PROFILE.get('hh_search_texts'))

HH_AREAS = [
    (None, 'All regions'),
    ('113', 'Russia'),
    ('40', 'Kazakhstan'),
    ('16', 'Belarus'),
]

HABR_SEARCH_TEXTS = _normalize_string_list(PROFILE.get('habr_search_texts'))


def hh_search(per_text: int = 10, integration_status: Optional[Dict[str, dict]] = None) -> List[dict]:
    """Search hh.ru vacancies via public API (no auth needed)."""
    seen: dict = {}
    error_buckets: Dict[tuple[str, str], int] = {}
    for text in HH_SEARCH_TEXTS:
        for area_id, area_name in HH_AREAS:
            for schedule in ('remote', ''):
                params: dict = {
                    'text': text,
                    'per_page': per_text,
                    'only_with_salary': 'false',
                    'search_field': 'name',
                }
                if area_id:
                    params['area'] = area_id
                if schedule:
                    params['schedule'] = schedule
                url = 'https://api.hh.ru/vacancies?' + urllib.parse.urlencode(params)
                time.sleep(0.4)  # не превышаем rate limit hh.ru
                try:
                    req = urllib.request.Request(
                        url,
                        headers={
                            'User-Agent': USER_AGENT,
                            'HH-User-Agent': 'JobPipeline/1.0 (contact@openclaw.local)',
                            'Accept': 'application/json',
                            'Accept-Language': 'ru-RU,ru;q=0.9,en;q=0.8',
                        },
                    )
                    with urllib.request.urlopen(req, timeout=20) as resp:
                        data = json.loads(resp.read().decode('utf-8'))
                    for item in data.get('items', []):
                        vacancy_url = canonicalize_url(item.get('alternate_url', '') or item.get('url', ''))
                        if not vacancy_url or vacancy_url in seen:
                            continue
                        employer = (item.get('employer') or {}).get('name', '') or ''
                        snippet = item.get('snippet') or {}
                        desc = clean_text(' '.join(filter(None, [snippet.get('requirement', ''), snippet.get('responsibility', '')])))
                        addr = item.get('address') or {}
                        loc_parts = [addr.get('city', ''), (item.get('area') or {}).get('name', '')]
                        location_str = ', '.join(p for p in loc_parts if p)
                        schedule_val = (item.get('schedule') or {}).get('name', '')
                        if 'удалённ' in schedule_val.lower() or 'remote' in schedule_val.lower():
                            location_str = ('Remote, ' + location_str).strip(', ')
                        role_name = clean_text(item.get('name', ''))
                        seen[vacancy_url] = {
                            'query': f'hh.ru: {text} ({area_name})',
                            'title': f'{employer} — {role_name}' if employer else role_name,
                            'url': vacancy_url,
                            'description': desc,
                            'site_name': 'hh.ru',
                            'source': 'hh.ru',
                            'location_hint': location_str,
                            'employer': employer,
                        }
                except Exception as exc:
                    category, message = classify_external_error(exc)
                    error_buckets[(category, message)] = error_buckets.get((category, message), 0) + 1
                time.sleep(0.3)
    if error_buckets:
        summarize_error_buckets('hh', error_buckets)
        top_category, top_message = max(error_buckets.items(), key=lambda item: item[1])[0]
        if integration_status is not None:
            set_integration_status(
                integration_status,
                'hh',
                state='degraded' if seen else 'error',
                error_category=top_category,
                message=top_message,
                results=len(seen),
                failures=sum(error_buckets.values()),
            )
    elif integration_status is not None:
        set_integration_status(
            integration_status,
            'hh',
            state='ok',
            error_category=None,
            message='hh.ru search succeeded',
            results=len(seen),
            failures=0,
        )
    log(f'[hh] fetched {len(seen)} unique vacancies')
    return list(seen.values())


def habr_search(per_text: int = 15, integration_status: Optional[Dict[str, dict]] = None) -> List[dict]:
    """Search Habr Career vacancies via public frontend API."""
    seen: dict = {}
    error_buckets: Dict[tuple[str, str], int] = {}
    for text in HABR_SEARCH_TEXTS:
        for remote_only in (True, False):
            params: dict = {
                'q': text,
                'type': 'all',
                'sort': 'date',
                'per_page': per_text,
                'page': 1,
            }
            if remote_only:
                params['remote'] = 'true'
            url = 'https://career.habr.com/api/frontend/vacancies?' + urllib.parse.urlencode(params)
            try:
                req = urllib.request.Request(
                    url,
                    headers={'User-Agent': USER_AGENT, 'Accept': 'application/json'},
                )
                with urllib.request.urlopen(req, timeout=20) as resp:
                    data = json.loads(resp.read().decode('utf-8'))
                for item in data.get('vacancies', []):
                    vacancy_id = item.get('id')
                    if not vacancy_id:
                        continue
                    vacancy_url = canonicalize_url(f'https://career.habr.com/vacancies/{vacancy_id}')
                    if vacancy_url in seen:
                        continue
                    company = (item.get('company') or {}).get('title', '') or ''
                    title = clean_text(item.get('title', ''))
                    cities = [c.get('title', '') for c in (item.get('cities') or []) if c.get('title')]
                    is_remote = bool(item.get('remote'))
                    location_str = ', '.join(cities)
                    if is_remote:
                        location_str = ('Remote, ' + location_str).strip(', ')
                    desc = clean_text(item.get('description', '') or '')
                    seen[vacancy_url] = {
                        'query': f'habr: {text}' + (' (remote)' if remote_only else ''),
                        'title': f'{title} — {company}' if company else title,
                        'url': vacancy_url,
                        'description': desc[:500],
                        'site_name': 'Habr Career',
                        'source': 'habr',
                        'location_hint': location_str,
                    }
            except Exception as exc:
                category, message = classify_external_error(exc)
                error_buckets[(category, message)] = error_buckets.get((category, message), 0) + 1
            time.sleep(0.3)
    if error_buckets:
        summarize_error_buckets('habr', error_buckets)
        top_category, top_message = max(error_buckets.items(), key=lambda item: item[1])[0]
        if integration_status is not None:
            set_integration_status(
                integration_status,
                'habr',
                state='degraded' if seen else 'error',
                error_category=top_category,
                message=top_message,
                results=len(seen),
                failures=sum(error_buckets.values()),
            )
    elif integration_status is not None:
        set_integration_status(
            integration_status,
            'habr',
            state='ok',
            error_category=None,
            message='Habr search succeeded',
            results=len(seen),
            failures=0,
        )
    log(f'[habr] fetched {len(seen)} unique vacancies')
    return list(seen.values())


# Sites covered by native API — skip Brave results for these to avoid stale/archived links
_NATIVE_API_HOSTS = ('hh.ru', 'career.habr.com', 'djinni.co')


def _is_native_api_url(url: str) -> bool:
    host = urllib.parse.urlsplit(url).netloc.lower()
    return any(host == h or host.endswith('.' + h) for h in _NATIVE_API_HOSTS)


def _normalize_url(url: str) -> str:
    """Normalize LinkedIn regional subdomains to www.linkedin.com."""
    parsed = urllib.parse.urlsplit(url)
    host = parsed.netloc.lower()
    if 'linkedin.com' in host and host != 'www.linkedin.com':
        parsed = parsed._replace(netloc='www.linkedin.com')
        url = urllib.parse.urlunsplit(parsed)
    return canonicalize_url(url)


def _is_valid_lever_url(url: str) -> bool:
    """Lever URLs must be jobs.lever.co/{company-slug}/{uuid}, not /vacancies/."""
    m = re.match(r'https?://jobs\.lever\.co/([^/]+)/([0-9a-f-]{36})', url)
    if not m:
        return False
    company_slug = m.group(1)
    # 'vacancies' is not a real company slug on Lever
    return company_slug not in ('vacancies', 'jobs', 'apply')


def build_candidates(brave_key: Optional[str], queries: List[str], per_query: int, integration_status: Optional[Dict[str, dict]] = None) -> List[dict]:
    if not brave_key:
        log('[search] Brave API key not set — skipping web search')
        if integration_status is not None:
            set_integration_status(
                integration_status,
                'brave',
                state='disabled',
                error_category='missing_credentials',
                message='BRAVE_API_KEY not set',
                results=0,
                failures=0,
            )
        return []
    seen = {}
    brave_disabled = False
    error_buckets: Dict[tuple[str, str], int] = {}
    for query in queries:
        if brave_disabled:
            break
        try:
            results = brave_search(brave_key, query, count=per_query)
        except urllib.error.HTTPError as exc:
            category, message = classify_external_error(exc)
            error_buckets[(category, message)] = error_buckets.get((category, message), 0) + 1
            if exc.code in (402, 429):
                log(f'[search] Brave quota/limit exceeded ({exc.code}) — skipping remaining queries')
                brave_disabled = True
            continue
        except Exception as exc:
            category, message = classify_external_error(exc)
            error_buckets[(category, message)] = error_buckets.get((category, message), 0) + 1
            continue
        for result in results:
            url = result['url']
            if not url:
                continue
            # Skip sites covered by native API (avoids archived/stale results)
            if _is_native_api_url(url):
                continue
            # Validate Lever URLs
            if 'lever.co' in url and not _is_valid_lever_url(url):
                log(f'[search] skipping invalid lever URL: {url}')
                continue
            url = _normalize_url(url)
            result['url'] = url
            current = seen.get(url)
            if not current or len(result.get('description', '')) > len(current.get('description', '')):
                seen[url] = result
        time.sleep(0.35)
    if error_buckets:
        summarize_error_buckets('search', error_buckets)
        top_category, top_message = max(error_buckets.items(), key=lambda item: item[1])[0]
        if integration_status is not None:
            set_integration_status(
                integration_status,
                'brave',
                state='degraded' if seen else 'error',
                error_category=top_category,
                message=top_message,
                results=len(seen),
                failures=sum(error_buckets.values()),
            )
    elif integration_status is not None:
        set_integration_status(
            integration_status,
            'brave',
            state='ok',
            error_category=None,
            message='Brave search succeeded',
            results=len(seen),
            failures=0,
        )
    return list(seen.values())


def notify_telegram(text: str, chat_id: str = TELEGRAM_CHAT_ID) -> None:
    """Send a plain-text message to a Telegram chat via openclaw message send."""
    if not chat_id:
        return
    try:
        result = subprocess.run(
            ['openclaw', 'message', 'send', '--channel', 'telegram', '--target', chat_id, '--message', text],
            capture_output=True, text=True, timeout=20,
        )
        if result.returncode != 0:
            log(f'[tg] send failed: {result.stderr.strip()}')
        else:
            log(f'[tg] sent ok')
    except Exception as exc:
        log(f'[tg] send error: {exc}')


def build_telegram_report(enriched: List[dict], notion_summary: dict, dry_run: bool) -> str:
    created = notion_summary.get('created', 0)
    updated = notion_summary.get('updated', 0)
    total = len(enriched)

    if total == 0:
        return '🔍 Поиск вакансий завершён — новых подходящих не нашлось.'

    lines = []
    if dry_run:
        lines.append(f'🔍 [dry-run] Найдено {total} вакансий (в Notion не записано)')
    else:
        parts = []
        if created:
            parts.append(f'добавлено {created} новых')
        if updated:
            parts.append(f'обновлено {updated}')
        lines.append(f'✅ Поиск завершён — {" и ".join(parts) if parts else "без изменений"}. Всего подходящих: {total}.')

    # Good matches — score >= 80
    top = [j for j in enriched if (j.get('match_score') or 0) >= 80]
    if top:
        lines.append('')
        lines.append('🔥 Обрати внимание — отличные совпадения:')
        for j in top[:3]:
            score = j.get('match_score', 0)
            company = j.get('company', '?')
            role = j.get('role', '?')
            url = j.get('url', '')
            lines.append(f'  ⭐ {company} — {role} (скор {score})')
            if url:
                lines.append(f'     {url}')

    # Possible fits — score 60-79
    possible = [j for j in enriched if 60 <= (j.get('match_score') or 0) < 80]
    if possible:
        lines.append('')
        lines.append(f'👀 Ещё {len(possible)} вакансий — стоит посмотреть:')
        for j in possible[:3]:
            company = j.get('company', '?')
            role = j.get('role', '?')
            lines.append(f'  • {company} — {role}')

    lines.append('')
    lines.append('📋 Все вакансии — в Notion.')
    return '\n'.join(lines)


def run_pipeline(args) -> dict:
    integration_status = init_integration_status()
    brave_key = env('BRAVE_API_KEY')
    notion_key = env('NOTION_API_KEY')
    openrouter_key = env('OPENROUTER_API_KEY')
    google_ai_key = env('GOOGLE_AI_API_KEY')
    if not brave_key:
        log('[pipeline] BRAVE_API_KEY not set — will use only hh.ru and Habr')
        set_integration_status(
            integration_status,
            'brave',
            state='disabled',
            error_category='missing_credentials',
            message='BRAVE_API_KEY not set',
            results=0,
            failures=0,
        )
    if not notion_key and not args.dry_run:
        raise SystemExit('NOTION_API_KEY missing')
    if args.dry_run:
        set_integration_status(integration_status, 'notion', state='disabled', error_category=None, message='dry-run mode', created=0, updated=0, failed=0)

    if openrouter_key:
        llm = OpenRouterClient(openrouter_key, args.model)
    elif google_ai_key:
        llm = OpenRouterClient(
            google_ai_key, args.model,
            base_url='https://generativelanguage.googleapis.com/v1beta/openai',
        )
    else:
        llm = OpenRouterClient(None, args.model)
    queries: List[str] = []
    candidates_brave: List[dict] = []
    if args.telegram_first:
        set_integration_status(
            integration_status,
            'brave',
            state='disabled',
            error_category=None,
            message='telegram-first mode',
            results=0,
            failures=0,
        )
        log('[pipeline] telegram-first mode enabled — skipping web query generation and Brave search')
    else:
        queries = generate_queries(llm, args.query_count, integration_status=integration_status)
        log(f'[pipeline] generated {len(queries)} queries')
        candidates_brave = build_candidates(brave_key, queries, args.per_query, integration_status=integration_status)
        log(f'[pipeline] brave candidates: {len(candidates_brave)}')

    # Merge hh.ru and Habr Career native API results
    candidates = candidates_brave
    if not args.skip_hh and not args.telegram_first:
        known_urls = {c['url'] for c in candidates}

        hh_results = hh_search(per_text=args.hh_per_text, integration_status=integration_status)
        new_hh = [r for r in hh_results if r['url'] not in known_urls]
        candidates = candidates + new_hh
        known_urls.update(r['url'] for r in new_hh)
        log(f'[pipeline] hh.ru added {len(new_hh)} new vacancies; total: {len(candidates)}')

        habr_results = habr_search(per_text=args.hh_per_text, integration_status=integration_status)
        new_habr = [r for r in habr_results if r['url'] not in known_urls]
        candidates = candidates + new_habr
        known_urls.update(r['url'] for r in new_habr)
        log(f'[pipeline] habr added {len(new_habr)} new vacancies; total: {len(candidates)}')
    else:
        disabled_reason = 'telegram-first mode' if args.telegram_first else 'skip_hh flag'
        set_integration_status(integration_status, 'hh', state='disabled', error_category=None, message=disabled_reason, results=0, failures=0)
        set_integration_status(integration_status, 'habr', state='disabled', error_category=None, message=disabled_reason, results=0, failures=0)

    # Telegram source (from tg_collector.py output)
    if args.tg_input:
        try:
            tg_data = json.loads(Path(args.tg_input).read_text())
            tg_raw = tg_data.get('jobs_raw', [])
            known_urls = {c['url'] for c in candidates}
            new_tg = []
            for raw_item in tg_raw:
                if not raw_item.get('url'):
                    continue
                normalized = normalize_telegram_source_url(raw_item)
                if normalized.get('url') in known_urls:
                    continue
                new_tg.append(normalized)
                known_urls.add(normalized['url'])
            candidates = candidates + new_tg
            log(f'[pipeline] telegram added {len(new_tg)} vacancies; total: {len(candidates)}')
            set_integration_status(integration_status, 'telegram', state='ok', error_category=None, message='Telegram input loaded', results=len(new_tg))
        except Exception as exc:
            category, message = classify_external_error(exc)
            log(f'[pipeline] tg-input error [{category}]: {message}')
            set_integration_status(integration_status, 'telegram', state='error', error_category=category, message=message, results=0)

    direct_sources_value = getattr(args, 'direct_sources', '')
    direct_source_limit = getattr(args, 'direct_source_limit', 25)
    if direct_sources_value:
        direct_source_names = [name.strip() for name in direct_sources_value.split(',') if name.strip()]
        direct_candidates = direct_source_search(direct_source_names, per_source=direct_source_limit, integration_status=integration_status)
        known_urls = {c['url'] for c in candidates}
        new_direct = [r for r in direct_candidates if r.get('url') and r['url'] not in known_urls]
        candidates = candidates + new_direct
        log(f'[pipeline] direct sources added {len(new_direct)} vacancies; total: {len(candidates)}')
    else:
        set_integration_status(
            integration_status,
            'direct_sources',
            state='disabled',
            error_category=None,
            message='direct sources disabled',
            results=0,
            failures=0,
        )

    enriched = []
    for item in candidates:
        item = normalize_telegram_source_url(item)
        if is_intermediate_job_url(item.get('url', '')):
            continue
        if item.get('source') == 'telegram':
            # Telegram collector already stores the original post text; keep it.
            item['page_excerpt'] = item.get('page_excerpt', '')
        elif likely_specific_job(item['url'], item['title'], item['description']):
            item['page_excerpt'] = fetch_page_excerpt(item['url'])
        else:
            item['page_excerpt'] = ''
        if not is_direct_source_qa_candidate(item):
            continue
        analysed = analyze_item(item, llm, integration_status=integration_status)
        if should_keep_job(analysed) and (analysed.get('match_score') or 0) >= args.min_score:
            enriched.append(analysed)
        time.sleep(0.15)

    enriched.sort(
        key=lambda x: (
            x.get('match_score', 0),
            1 if x.get('russian_language') else 0,
            russian_source_priority(x.get('source', '')),
        ),
        reverse=True,
    )
    enriched = enriched[: args.max_results]
    notion_summary = {'created': 0, 'updated': 0}

    if not args.dry_run:
        notion = NotionClient(notion_key, args.notion_data_source_id, args.notion_database_id)
        supported_properties: Optional[set[str]] = None
        allow_auto_apply = False
        try:
            schema = notion.get_database_schema()
            if schema:
                supported_properties = set(schema.keys())
                allow_auto_apply = NOTION_AUTO_APPLY_FIELDS.issubset(supported_properties)
            else:
                # Some Notion setups return an empty schema payload even though
                # the database is writable. In that case we should not block
                # writes by filtering every property out locally.
                supported_properties = None
                allow_auto_apply = False
                current = integration_status.get('notion', {})
                if current.get('state') in ('unknown', 'ok'):
                    set_integration_status(
                        integration_status,
                        'notion',
                        state='degraded',
                        error_category='provider_error',
                        message='schema probe returned empty properties; writing without local schema filter',
                        created=0,
                        updated=0,
                        failed=0,
                    )
        except Exception as exc:
            category, message = classify_external_error(exc)
            log(f'[notion] schema probe failed [{category}]: {message}')
            set_integration_status(integration_status, 'notion', state='degraded', error_category=category, message=f'schema probe failed: {message}', created=0, updated=0, failed=0)

        by_url: Dict[str, dict] = {}
        try:
            pages = notion.query_all_pages()
            by_url = existing_urls(pages)
            current = integration_status.get('notion', {})
            if current.get('state') == 'unknown':
                set_integration_status(integration_status, 'notion', state='ok', error_category=None, message='Notion sync ready', created=0, updated=0, failed=0)
        except Exception as exc:
            category, message = classify_external_error(exc)
            log(f'[notion] query failed [{category}]: {message}')
            set_integration_status(integration_status, 'notion', state='error', error_category=category, message=message, created=0, updated=0, failed=len(enriched))

        if by_url or integration_status.get('notion', {}).get('state') != 'error':
            for job in enriched:
                try:
                    existing = by_url.get(job['url'])
                    if existing:
                        notion.update_page(existing['id'], build_properties(job, create=False, supported_properties=supported_properties, allow_auto_apply=allow_auto_apply))
                        notion_summary['updated'] += 1
                    else:
                        notion.create_page(build_properties(job, create=True, supported_properties=supported_properties, allow_auto_apply=allow_auto_apply))
                        notion_summary['created'] += 1
                except urllib.error.HTTPError as exc:
                    category, message = classify_external_error(exc)
                    log(f'[notion] skip {job.get("url","?")} [{category}] — {message}')
                    notion_summary.setdefault('failed_items', []).append({
                        'url': job.get('url', ''),
                        'category': category,
                        'message': message,
                    })
                    notion_summary['failed'] = notion_summary.get('failed', 0) + 1
                except Exception as exc:
                    category, message = classify_external_error(exc)
                    log(f'[notion] skip {job.get("url","?")} [{category}] — {message}')
                    notion_summary.setdefault('failed_items', []).append({
                        'url': job.get('url', ''),
                        'category': category,
                        'message': message,
                    })
                    notion_summary['failed'] = notion_summary.get('failed', 0) + 1
                time.sleep(0.35)

        notion_state = 'ok'
        notion_message = 'Notion sync completed'
        notion_error_category = None
        if notion_summary.get('failed'):
            notion_state = 'degraded' if notion_summary.get('created') or notion_summary.get('updated') else 'error'
            notion_error_category = notion_summary.get('failed_items', [{}])[0].get('category')
            notion_message = notion_summary.get('failed_items', [{}])[0].get('message', 'Notion write failed')
        elif integration_status.get('notion', {}).get('state') == 'degraded':
            notion_state = 'degraded'
            notion_message = integration_status['notion'].get('message', notion_message)
            notion_error_category = integration_status['notion'].get('error_category')
        set_integration_status(
            integration_status,
            'notion',
            state=notion_state,
            error_category=notion_error_category,
            message=notion_message,
            created=notion_summary.get('created', 0),
            updated=notion_summary.get('updated', 0),
            failed=notion_summary.get('failed', 0),
        )

    run_data = {
        'ran_at': now_iso(),
        'profile': PROFILE,
        'profile_file': PROFILE.get('profile_file'),
        'queries': queries,
        'candidate_count': len(candidates),
        'jobs': enriched,
        'notion': notion_summary,
        'dry_run': args.dry_run,
        'integration_status': integration_status,
    }
    out_path = RUNS_DIR / f'run-{dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")}.json'
    out_path.write_text(json.dumps(run_data, ensure_ascii=False, indent=2), encoding='utf-8')

    if not args.no_notify:
        report = build_telegram_report(enriched, notion_summary, args.dry_run)
        notify_telegram(report, chat_id=args.telegram_chat_id)

    return {'run_file': str(out_path), **run_data}


def parse_args():
    parser = argparse.ArgumentParser(description='Search vacancies for a configurable candidate profile and optionally sync results to Notion.')
    parser.add_argument('--dry-run', action='store_true', help='Search and analyse but do not write to Notion')
    parser.add_argument('--query-count', type=int, default=20)
    parser.add_argument('--per-query', type=int, default=10)
    parser.add_argument('--max-results', type=int, default=40)
    parser.add_argument('--min-score', type=int, default=50)
    parser.add_argument('--model', default=env('JOB_PIPELINE_MODEL', DEFAULT_MODEL))
    parser.add_argument('--profile-file', default=os.getenv('JOB_PIPELINE_PROFILE_FILE', str(DEFAULT_PROFILE_FILE)), help='Path to search profile JSON file')
    parser.add_argument('--telegram-first', action='store_true', help='Use Telegram as the primary source and skip web-search providers')
    parser.add_argument('--direct-sources', default=os.getenv('JOB_PIPELINE_DIRECT_SOURCES', PROFILE.get('default_direct_sources', '')), help='Comma-separated direct sources to crawl')
    parser.add_argument('--direct-source-limit', type=int, default=int(os.getenv('JOB_PIPELINE_DIRECT_SOURCE_LIMIT', '25')), help='Maximum direct sitemap URLs per source')
    parser.add_argument('--skip-hh', action='store_true', help='Skip hh.ru native API search')
    parser.add_argument('--hh-per-text', type=int, default=15, help='hh.ru results per search text')
    parser.add_argument('--notion-data-source-id', default=os.getenv('JOB_PIPELINE_NOTION_DATA_SOURCE_ID', DEFAULT_NOTION_DATA_SOURCE_ID))
    parser.add_argument('--notion-database-id', default=os.getenv('JOB_PIPELINE_NOTION_DATABASE_ID', DEFAULT_NOTION_DATABASE_ID))
    parser.add_argument('--no-notify', action='store_true', help='Do not send Telegram notification')
    parser.add_argument('--telegram-chat-id', default=TELEGRAM_CHAT_ID, help='Telegram chat ID to notify')
    parser.add_argument('--tg-input', default=None, help='JSON file from tg_collector.py — добавить Telegram вакансии')
    return parser.parse_args()


if __name__ == '__main__':
    args = parse_args()
    apply_search_profile(args.profile_file)
    result = run_pipeline(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
