#!/usr/bin/env python3
"""Тесты pipeline: unit + интеграционные."""
import sys, os, json, tempfile, unittest, urllib.request, urllib.parse, importlib.util
from unittest import mock

# Загружаем .env вручную до импорта pipeline
_env_path = os.path.join(os.path.dirname(__file__), '../../.env')
if os.path.exists(_env_path):
    with open(_env_path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, _, v = line.partition('=')
                os.environ.setdefault(k.strip(), v.strip())

import vacancy_pipeline as vp

_tg_spec = importlib.util.spec_from_file_location('tg_collector', os.path.join(os.path.dirname(__file__), 'tg_collector.py'))
tg = importlib.util.module_from_spec(_tg_spec)
_tg_spec.loader.exec_module(tg)

PASS = '\033[92m✓\033[0m'
FAIL = '\033[91m✗\033[0m'


class TestUrlFilters(unittest.TestCase):
    """URL-фильтры: нативные API, нормализация, Lever."""

    def test_native_hh(self):
        self.assertTrue(vp._is_native_api_url('https://hh.ru/vacancy/123'))

    def test_native_habr(self):
        self.assertTrue(vp._is_native_api_url('https://career.habr.com/vacancies/1'))

    def test_native_djinni(self):
        self.assertTrue(vp._is_native_api_url('https://djinni.co/jobs/123'))

    def test_not_native_linkedin(self):
        self.assertFalse(vp._is_native_api_url('https://www.linkedin.com/jobs/view/123'))

    def test_not_native_lever(self):
        self.assertFalse(vp._is_native_api_url('https://jobs.lever.co/company/uuid'))

    def test_normalize_linkedin_regional(self):
        url = 'https://es.linkedin.com/jobs/view/123'
        result = vp._normalize_url(url)
        self.assertIn('www.linkedin.com', result)

    def test_normalize_linkedin_ec(self):
        url = 'https://ec.linkedin.com/jobs/view/456'
        result = vp._normalize_url(url)
        self.assertIn('www.linkedin.com', result)

    def test_normalize_strips_utm(self):
        url = 'https://hh.ru/vacancy/123?utm_source=foo&utm_medium=bar'
        result = vp._normalize_url(url)
        self.assertNotIn('utm_source', result)

    def test_lever_valid(self):
        self.assertTrue(vp._is_valid_lever_url(
            'https://jobs.lever.co/stripe/550e8400-e29b-41d4-a716-446655440000'))

    def test_lever_invalid_vacancies_slug(self):
        self.assertFalse(vp._is_valid_lever_url(
            'https://jobs.lever.co/vacancies/550e8400-e29b-41d4-a716-446655440000'))

    def test_lever_invalid_jobs_slug(self):
        self.assertFalse(vp._is_valid_lever_url(
            'https://jobs.lever.co/jobs/550e8400-e29b-41d4-a716-446655440000'))

    def test_lever_invalid_no_uuid(self):
        self.assertFalse(vp._is_valid_lever_url('https://jobs.lever.co/company/'))

    def test_direct_tg_sources_are_specific(self):
        self.assertTrue(vp.likely_specific_job('https://talanto.work/jobs/3bc03ca0-90de-4601-bc3a-b252f5c7c983', 'QA Engineer', 'remote'))
        self.assertTrue(vp.likely_specific_job('https://ingamejob.com/job/middle-qa-engineer-40', 'Middle QA Engineer', 'Company: Hypercell Games'))
        self.assertFalse(vp.likely_specific_job('https://ingamejob.com/en', 'inGame Job', 'all jobs'))

    def test_intermediate_job_urls_detected(self):
        self.assertTrue(vp.is_intermediate_job_url('https://telegra.ph/AQA-Java-Middle-04-05'))
        self.assertTrue(vp.is_intermediate_job_url('https://www.linkedin.com/posts/abc'))
        self.assertTrue(vp.is_intermediate_job_url('https://valuesvalue.com/'))
        self.assertFalse(vp.is_intermediate_job_url('https://talanto.work/jobs/3bc03ca0-90de-4601-bc3a-b252f5c7c983'))

    def test_talento_alias_is_normalized(self):
        self.assertEqual(
            vp.canonicalize_url('https://talento.works/jobs/123?utm_source=x'),
            'https://talanto.work/jobs/123',
        )
        self.assertEqual(vp.source_from_url('https://talento.works/jobs/123'), 'talanto')


class TestTelegramCollectorUrls(unittest.TestCase):
    def test_markdown_url_prefers_direct_job_page(self):
        text = (
            'Откликнуться: [https://talanto.work/jobs/ffe7972d-ee84-4289-8be1-e0f429deea25]'
            '(https://talanto.work/jobs/ffe7972d-ee84-4289-8be1-e0f429deea25)\n'
            'Репост в канал: https://t.me/qajoboffer/123'
        )
        urls = tg.extract_urls(text)
        chosen = tg.choose_vacancy_url(urls, '@qajoboffer', 123)
        self.assertEqual(chosen, 'https://talanto.work/jobs/ffe7972d-ee84-4289-8be1-e0f429deea25')

    def test_low_priority_tracking_url_is_not_preferred(self):
        urls = [
            'https://utm.io/unwfU',
            'https://t.me/qa_junior_jobs/204',
            'https://getmatch.ru/vacancies/16346-head-of-qa-social',
        ]
        chosen = tg.choose_vacancy_url(urls, '@qa_junior_jobs', 204)
        self.assertEqual(chosen, 'https://getmatch.ru/vacancies/16346-head-of-qa-social')

    def test_pipeline_normalizes_telegram_url_to_direct_vacancy(self):
        item = {
            'source': 'telegram',
            'url': 'https://t.me/qajoboffer/123',
            'title': 'QA Engineer',
            'description': 'Отклик: https://geekjob.ru/vacancy/12345-qa-engineer',
            'page_excerpt': 'Репост: https://t.me/qajoboffer/123',
        }
        normalized = vp.normalize_telegram_source_url(item)
        self.assertEqual(normalized['url'], 'https://geekjob.ru/vacancy/12345-qa-engineer')

    def test_article_links_stay_lower_than_direct_vacancy(self):
        urls = [
            'https://telegra.ph/qa-job-roundup-04-21',
            'https://vc.ru/hr/qa-roundup',
            'https://getmatch.ru/vacancies/16346-head-of-qa-social',
        ]
        chosen = tg.choose_vacancy_url(urls, '@qa_jobs', 42)
        self.assertEqual(chosen, 'https://getmatch.ru/vacancies/16346-head-of-qa-social')

    def test_company_homepage_is_lower_than_direct_job(self):
        urls = [
            'https://www.autocrm.ru/',
            'https://talanto.work/jobs/d21c1f43-22c2-42c9-8bd8-93be0befeb0e',
        ]
        chosen = tg.choose_vacancy_url(urls, '@qa_junior_jobs', 201)
        self.assertEqual(chosen, 'https://talanto.work/jobs/d21c1f43-22c2-42c9-8bd8-93be0befeb0e')


class TestDirectSourceHelpers(unittest.TestCase):
    def test_parse_sitemap_index(self):
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            '<sitemap><loc>https://example.com/jobs.xml</loc></sitemap>'
            '</sitemapindex>'
        )
        sitemaps, entries = vp.parse_sitemap_document(xml)
        self.assertEqual(sitemaps, ['https://example.com/jobs.xml'])
        self.assertEqual(entries, [])

    def test_parse_urlset(self):
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            '<url><loc>https://talanto.work/jobs/abc</loc><lastmod>2026-04-20</lastmod></url>'
            '</urlset>'
        )
        sitemaps, entries = vp.parse_sitemap_document(xml)
        self.assertEqual(sitemaps, [])
        self.assertEqual(entries, [{'loc': 'https://talanto.work/jobs/abc', 'lastmod': '2026-04-20'}])

    def test_title_from_direct_url(self):
        self.assertEqual(vp.title_from_direct_url('https://getmatch.ru/vacancies/16346-head-of-qa-social'), 'head of qa social')

    def test_direct_source_relevance_prefers_manual_junior_qa(self):
        better = vp.direct_source_relevance('getmatch', 'https://getmatch.ru/vacancies/1-junior-manual-qa', 'junior manual qa')
        worse = vp.direct_source_relevance('getmatch', 'https://getmatch.ru/vacancies/2-head-of-platform', 'head of platform')
        self.assertGreater(better, worse)

    def test_direct_source_search_filters_by_pattern(self):
        status = vp.init_integration_status()
        fake_entries = [
            {'loc': 'https://talanto.work/jobs/abc', 'lastmod': '2026-04-20'},
            {'loc': 'https://talanto.work/blog/post', 'lastmod': '2026-04-21'},
        ]
        with mock.patch.object(vp, 'collect_sitemap_urls', return_value=fake_entries):
            results = vp.direct_source_search(['talanto'], per_source=10, integration_status=status)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['url'], 'https://talanto.work/jobs/abc')
        self.assertEqual(status['direct_sources']['state'], 'ok')

    def test_extract_links_from_html_resolves_relative_links(self):
        html = '<a href="/projects/5501397/provesti-qa-testirovanie.html">QA</a>'
        links = vp.extract_links_from_html(html, 'https://www.fl.ru/projects/category/programmirovanie/rabota-qa-testirovshikom/')
        self.assertEqual(links, ['https://www.fl.ru/projects/5501397/provesti-qa-testirovanie.html'])

    def test_direct_source_search_reads_listing_sources(self):
        status = vp.init_integration_status()
        html = (
            '<a href="/projects/5501397/provesti-qa-testirovanie-dlya-priemki-veb-sayta.html">QA</a>'
            '<a href="/users/freelancer/">not a project</a>'
        )
        with mock.patch.object(vp, 'fetch_text_url', return_value=html):
            results = vp.direct_source_search(['flru'], per_source=10, integration_status=status)
        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0]['url'],
            'https://www.fl.ru/projects/5501397/provesti-qa-testirovanie-dlya-priemki-veb-sayta.html',
        )
        self.assertEqual(results[0]['source'], 'flru')
        self.assertEqual(status['direct_sources']['state'], 'ok')

    def test_new_freelance_sources_are_specific(self):
        self.assertTrue(vp.likely_specific_job('https://www.fl.ru/projects/5501397/provesti-qa-testirovanie.html', 'QA тестирование', ''))
        self.assertTrue(vp.likely_specific_job('https://freelancehunt.com/en/project/testuvalnik-qa/1542980.html', 'Tester QA', ''))
        self.assertTrue(vp.likely_specific_job('https://www.weblancer.net/freelance/testirovanie-po-29/qa-analitik-407583/', 'QA аналитик', ''))
        self.assertTrue(vp.likely_specific_job('https://www.qajobboard.com/jobs/manual-qa-lead-1326d409', 'Manual QA Lead', ''))


class TestInferCompanyRole(unittest.TestCase):
    """Извлечение компании и роли из тайтлов. Функция возвращает tuple(company, role)."""

    def test_hh_title(self):
        item = {'title': 'Яндекс — QA Engineer', 'employer': 'Яндекс'}
        company, role = vp.infer_company_role(item)
        self.assertEqual(company, 'Яндекс')
        self.assertIn('QA', role)

    def test_employer_field_priority(self):
        item = {'title': 'Неизвестно — QA', 'employer': 'Сбербанк'}
        company, role = vp.infer_company_role(item)
        self.assertEqual(company, 'Сбербанк')

    def test_habr_role_company_format(self):
        item = {'title': 'QA Engineer — Tinkoff', 'url': 'https://career.habr.com/vacancies/1'}
        company, role = vp.infer_company_role(item)
        self.assertTrue(len(company) > 0)
        self.assertTrue(len(role) > 0)

    def test_empty_title(self):
        item = {'title': '', 'url': 'https://example.com'}
        company, role = vp.infer_company_role(item)
        self.assertIsInstance(company, str)
        self.assertIsInstance(role, str)

    def test_telegram_company_role_normalized(self):
        item = {
            'source': 'telegram',
            'url': 'https://t.me/qa_jobs/255693',
            'title': '#вакансия #C# #QA #Fullstack #удаленка',
            'description': 'Вакансия: QA Fullstack C# Компания: Зонтик Локация: РФ Формат работы: удаленно',
            'page_excerpt': 'Вакансия: QA Fullstack C# Компания: Зонтик',
            'employer': 'Зонтик',
        }
        company, role = vp.infer_company_role(item)
        self.assertEqual(company, 'Зонтик')
        self.assertIn('QA Fullstack C#', role)

    def test_telegram_explicit_labels_parsed(self):
        item = {
            'source': 'telegram',
            'url': 'https://t.me/qa_jobs/255700',
            'title': '#вакансия #QA #manual #удаленка',
            'description': '**Компания:** ООО «ИТ» **Локация:** РФ',
            'page_excerpt': (
                '#вакансия #QA #manual\n'
                '**Компания:** ООО «ИТ»\n'
                '**Позиция:** Тестировщик ПО (Manual QA)\n'
                '**Локация:** РФ\n'
            ),
            'employer': '** ООО «ИТ»',
        }
        company, role = vp.infer_company_role(item)
        self.assertEqual(company, 'ООО «ИТ»')
        self.assertIn('Manual QA', role)

    def test_telegram_talanto_noise_trimmed(self):
        item = {
            'source': 'telegram',
            'url': 'https://talanto.work/jobs/a3ee281a-aa89-4118-b60d-7c0709f357ad',
            'title': '**Manual QA Middle Engineer**',
            'description': 'Формат: удаленно ЗП: от 80 000 до 90 000 ₽ Компания: Ведомости Проектная занятость',
            'page_excerpt': (
                '**Manual QA Middle Engineer**\n\n'
                'Формат: удаленно\n'
                'ЗП: от 80 000 до 90 000 ₽\n'
                'Компания: Ведомости\n'
                'Проектная занятость\n'
                'Откликнуться: https://talanto.work/jobs/a3ee281a-aa89-4118-b60d-7c0709f357ad\n'
                'Больше вакансий в Max'
            ),
            'employer': 'Ведомости',
        }
        company, role = vp.infer_company_role(item)
        self.assertEqual(company, 'Ведомости')
        self.assertEqual(role, 'Manual QA Middle Engineer')

    def test_talanto_excerpt_role_company_parsed(self):
        item = {
            'source': 'talanto',
            'url': 'https://talanto.work/jobs/8c1f21b9-3bfa-4a2d-841e-205702f51d4a',
            'title': '8c1f21b9 3bfa 4a2d 841e 205702f51d4a',
            'page_excerpt': 'Fullstack QA Engineer — Aston | Talanto | Aston — аккредитованная аутсорсинговая IT-компания',
        }
        company, role = vp.infer_company_role(item)
        self.assertEqual(company, 'Aston')
        self.assertEqual(role, 'Fullstack QA Engineer')

    def test_getmatch_excerpt_role_company_parsed(self):
        item = {
            'source': 'getmatch',
            'url': 'https://getmatch.ru/vacancies/16346-head-of-qa-social',
            'title': 'head of qa social',
            'page_excerpt': 'Вакансия Head of QA Social, работа в Т-Банк, Москва, гибрид — Getmatch',
        }
        company, role = vp.infer_company_role(item)
        self.assertEqual(company, 'Т-Банк')
        self.assertEqual(role, 'Head of QA Social')

    def test_direct_source_qa_prefilter_accepts_qa_page(self):
        item = {
            'source': 'talanto',
            'title': 'uuid',
            'page_excerpt': 'Fullstack QA Engineer — Aston | Talanto | Aston — аккредитованная аутсорсинговая IT-компания',
            'url': 'https://talanto.work/jobs/8c1f21b9-3bfa-4a2d-841e-205702f51d4a',
        }
        self.assertTrue(vp.is_direct_source_qa_candidate(item))

    def test_direct_source_qa_prefilter_rejects_non_qa_page(self):
        item = {
            'source': 'talanto',
            'title': 'uuid',
            'page_excerpt': 'Инженер сопровождения систем ипотечного кредитования — Т1 | Talanto | Обязанности и Linux',
            'url': 'https://talanto.work/jobs/b0f2809f-7738-41d3-9ca6-0a1a3428d63b',
        }
        self.assertFalse(vp.is_direct_source_qa_candidate(item))


class TestHeuristicAnalysis(unittest.TestCase):
    """Эвристический анализ: архив, скоринг, фильтрация."""

    def _base_item(self, **kwargs):
        base = {
            'title': 'QA Engineer', 'description': 'testing',
            'page_excerpt': '', 'company': 'Test', 'role': 'QA',
            'source': 'hh.ru', 'query': 'test query',
            'url': 'https://hh.ru/vacancy/123',
        }
        base.update(kwargs)
        return base

    def test_archived_by_excerpt(self):
        item = self._base_item(page_excerpt='ARCHIVED: вакансия в архиве')
        result = vp.heuristic_analysis(item)
        self.assertFalse(result['is_actual_job'])
        self.assertEqual(result['match_score'], 0)

    def test_archived_by_text(self):
        # heuristic_analysis детектирует: 'архив', 'вакансия в архиве', 'this job is no longer'
        item = self._base_item(description='вакансия в архиве больше не активна')
        result = vp.heuristic_analysis(item)
        self.assertFalse(result['is_actual_job'])

    def test_good_qa_vacancy(self):
        item = self._base_item(
            title='Manual QA Engineer',
            description='ручное тестирование web-приложений, написание тест-кейсов, баг-репорты',
            page_excerpt='Вакансия QA Engineer. Зарплата 100000 руб.',
            company='TestCo', role='Manual QA Engineer',
        )
        result = vp.heuristic_analysis(item)
        self.assertTrue(result['is_actual_job'])
        self.assertGreater(result['match_score'], 40)
        self.assertIn(result['fit'], ['good fit', 'possible fit', 'bad fit'])

    def test_russian_language_gets_priority_signal(self):
        item = self._base_item(
            title='Тестировщик',
            description='русскоязычная команда, ручное тестирование, удаленно',
            page_excerpt='Работа на русском языке, баг-репорты и чек-листы',
            url='https://career.habr.com/vacancies/1',
        )
        result = vp.heuristic_analysis(item)
        self.assertTrue(result['russian_language'])
        self.assertGreaterEqual(result['match_score'], 50)

    def test_automation_only_bad_fit(self):
        item = self._base_item(
            title='SDET Automation Engineer',
            description='selenium pytest автоматизация тестирования python robot framework',
            url='https://linkedin.com/jobs/view/123',
        )
        result = vp.heuristic_analysis(item)
        self.assertTrue(result['automation_only'])

    def test_score_range(self):
        item = self._base_item(title='QA Tester', description='manual testing')
        result = vp.heuristic_analysis(item)
        self.assertGreaterEqual(result['match_score'], 0)
        self.assertLessEqual(result['match_score'], 100)

    def test_non_qa_job_filtered_out(self):
        job = {
            'is_actual_job': True,
            'title': 'C++ Developer',
            'role': 'Backend Developer',
            'description': 'linux docker c++',
            'page_excerpt': 'Разработчик на C++',
            'notes': '',
        }
        self.assertFalse(vp.should_keep_job(job))

    def test_lead_qa_role_filtered_out(self):
        job = {
            'is_actual_job': True,
            'title': 'Head of QA',
            'role': 'Head of QA',
            'description': 'manual testing strategy team leadership',
            'page_excerpt': 'руководитель тестирования',
            'notes': '',
        }
        self.assertFalse(vp.should_keep_job(job))

    def test_compose_llm_notes_includes_structured_sections(self):
        analysis = {
            'company': 'TestCo',
            'role': 'Manual QA Engineer',
            'summary': 'Роль выглядит реальной и ориентированной на ручное тестирование.',
            'strengths': ['Есть ручное тестирование web-приложений', 'Нужны баг-репорты и чек-листы'],
            'risks': ['Ожидают 2+ года опыта'],
            'missing_requirements': ['Не подтвержден SQL'],
            'tailored_hooks': ['Подчеркнуть UAT и API testing в Instashop.kz'],
            'apply_recommendation': 'maybe_apply',
            'seniority': 'junior-mid',
            'notes': 'Вакансия ближе к junior+/middle-, но профиль частично совпадает.',
        }
        notes = vp._compose_llm_notes(analysis, 'FallbackCo', 'FallbackRole')
        self.assertIn('Сильные совпадения', notes)
        self.assertIn('Риски', notes)
        self.assertIn('Чего может не хватать', notes)
        self.assertIn('Что обязательно подсветить в отклике', notes)
        self.assertIn('можно откликаться выборочно', notes)

    def test_extract_vacancy_signals_pulls_specific_requirements(self):
        item = self._base_item(
            title='Тестировщик Telegram-бота',
            description='Нужны bug reports, checklist, API testing via Postman',
            page_excerpt='Проверка Telegram-бота, REST API, Android client, Jira',
        )
        signals = vp.extract_vacancy_signals(item)
        joined = ' '.join(signals)
        self.assertIn('postman', joined)
        self.assertIn('telegram', joined)

    def test_analyze_item_uses_llm_structured_notes(self):
        item = self._base_item(
            title='Manual QA Engineer',
            description='ручное тестирование и API',
            page_excerpt='Нужны баг-репорты, чек-листы и Postman',
            company='TestCo',
            role='Manual QA Engineer',
        )
        llm = vp.OpenRouterClient('token', 'openrouter/free')
        llm_payload = {
            'is_actual_job': True,
            'company': 'TestCo',
            'role': 'Manual QA Engineer',
            'location': 'Remote',
            'remote': True,
            'russian_language': True,
            'manual_qa': True,
            'automation_only': False,
            'seniority': 'junior',
            'fit': 'good fit',
            'match_score': 84,
            'summary': 'Роль хорошо совпадает с ручным тестированием и API.',
            'strengths': ['Есть API testing', 'Есть чек-листы'],
            'risks': ['Нужно быстро влиться в процессы'],
            'missing_requirements': [],
            'tailored_hooks': ['Упомянуть Postman и UAT'],
            'apply_recommendation': 'apply',
            'notes': 'Сильный вариант.',
            'cover_letter': 'Здравствуйте! Это общий черновик. Буду рад обсудить подробнее. С уважением, Сергей',
        }
        better_letter = (
            'Здравствуйте! Откликаюсь на роль Manual QA Engineer в TestCo. '
            'Вижу, что у вас важны API testing via Postman и test cases, и это напрямую пересекается с моим опытом '
            'в Instashop.kz, где я проверял API-интеграции и описывал сценарии в чек-листах и тест-кейсах. '
            'Также у меня есть опыт UAT и документирования багов для команды разработки. '
            'Буду рад обсудить подробнее. С уважением, Сергей'
        )
        with mock.patch.object(vp, 'llm_analyze', return_value=llm_payload), \
             mock.patch.object(vp, 'llm_cover_letter', return_value=better_letter):
            result = vp.analyze_item(item, llm)
        self.assertEqual(result['analysis_source'], 'llm')
        self.assertIn('Сильные совпадения', result['notes'])
        self.assertIn('Рекомендация: откликаться.', result['notes'])
        self.assertIn('API testing via Postman', result['cover_letter'])

    def test_letter_looks_specific_requires_anchor_and_signal(self):
        good = vp.letter_looks_specific(
            'Здравствуйте! Откликаюсь на роль QA Engineer в TestCo. У вас важны Postman и API testing, и я использовал Postman в Instashop.kz. Буду рад обсудить подробнее. С уважением, Сергей',
            'TestCo',
            'QA Engineer',
            ['postman', 'api testing'],
        )
        bad = vp.letter_looks_specific(
            'Здравствуйте! У меня есть опыт тестирования. Буду рад обсудить подробнее. С уважением, Сергей',
            'TestCo',
            'QA Engineer',
            ['postman', 'api testing'],
        )
        self.assertTrue(good)
        self.assertFalse(bad)

    def test_russian_source_priority_prefers_local_sources(self):
        self.assertGreater(vp.russian_source_priority('telegram'), vp.russian_source_priority('qajobboard'))
        self.assertGreater(vp.russian_source_priority('hh.ru'), vp.russian_source_priority('wellfound'))

    def test_apply_language_priority_boosts_russian_jobs(self):
        job = {
            'source': 'telegram',
            'title': 'Тестировщик',
            'description': 'Удаленно, русскоязычная команда',
            'page_excerpt': '',
            'notes': '',
            'match_score': 60,
            'russian_language': False,
        }
        boosted = vp.apply_language_priority(dict(job))
        self.assertTrue(boosted['russian_language'])
        self.assertGreater(boosted['match_score'], 60)


class TestBuildProperties(unittest.TestCase):
    """Notion build_properties: формат полей."""

    def _make_job(self, **kwargs):
        base = {
            'company': 'TestCo', 'role': 'QA Engineer', 'url': 'https://example.com/job/1',
            'source': 'hh.ru', 'match_score': 75, 'fit': 'good fit',
            'cover_letter': 'Здравствуйте!', 'notes': 'Хорошая вакансия',
            'location': 'Алматы', 'remote': True, 'russian_language': True,
            'manual_qa': True, 'automation_only': False, 'date_found': '2026-04-12',
        }
        base.update(kwargs)
        return base

    def test_create_has_status(self):
        props = vp.build_properties(self._make_job(), create=True)
        self.assertIn('Status', props)

    def test_update_no_status(self):
        props = vp.build_properties(self._make_job(), create=False)
        self.assertNotIn('Status', props)

    def test_company_is_title(self):
        props = vp.build_properties(self._make_job(), create=False)
        self.assertIn('title', props['Company'])

    def test_url_field(self):
        props = vp.build_properties(self._make_job(), create=False)
        self.assertEqual(props['URL'], {'url': 'https://example.com/job/1'})

    def test_match_score_number(self):
        props = vp.build_properties(self._make_job(match_score=85), create=False)
        self.assertEqual(props['Match Score'], {'number': 85})

    def test_remote_checkbox(self):
        props = vp.build_properties(self._make_job(remote=True), create=False)
        self.assertEqual(props['Remote'], {'checkbox': True})

    def test_date_found_format(self):
        props = vp.build_properties(self._make_job(date_found='2026-04-12'), create=False)
        self.assertEqual(props['Date Found']['date']['start'], '2026-04-12')

    def test_fit_select(self):
        props = vp.build_properties(self._make_job(fit='good fit'), create=False)
        self.assertEqual(props['Fit']['select']['name'], 'good fit')

    def test_long_company_truncated(self):
        props = vp.build_properties(self._make_job(company='A' * 300), create=False)
        title_content = props['Company']['title'][0]['text']['content']
        self.assertLessEqual(len(title_content), 200)

    def test_auto_apply_fields_can_be_disabled(self):
        props = vp.build_properties(self._make_job(), create=True, allow_auto_apply=False)
        self.assertNotIn('Auto-apply', props)


class TestFallbacks(unittest.TestCase):
    def test_fallback_queries_are_russian_first(self):
        queries = vp.fallback_queries(8)
        joined = ' '.join(queries).lower()
        self.assertIn('hh.ru/vacancy', joined)
        self.assertIn('career.habr.com/vacancies', joined)
        self.assertNotIn('serbia', joined)
        self.assertNotIn('belgrade', joined)

    def test_generate_queries_falls_back_and_sets_status(self):
        llm = vp.OpenRouterClient('token', 'model')
        status = vp.init_integration_status()
        with mock.patch.object(llm, 'chat_json', side_effect=ValueError('empty response')):
            queries = vp.generate_queries(llm, 3, integration_status=status)
        self.assertEqual(len(queries), 3)
        self.assertEqual(status['llm']['state'], 'degraded')
        self.assertTrue(status['llm']['fallback_used'])

    def test_build_candidates_tracks_quota_errors(self):
        status = vp.init_integration_status()
        err = urllib.error.HTTPError(
            url='https://api.search.brave.com',
            code=402,
            msg='Payment Required',
            hdrs=None,
            fp=None,
        )
        with mock.patch.object(vp, 'brave_search', side_effect=err):
            candidates = vp.build_candidates('token', ['qa engineer'], 1, integration_status=status)
        self.assertEqual(candidates, [])
        self.assertEqual(status['brave']['error_category'], 'quota_exceeded')
        self.assertIn(status['brave']['state'], ('error', 'degraded'))

    def test_custom_profile_can_drive_queries(self):
        original = vp.PROFILE.get('profile_file')
        custom = {
            'profile_name': 'support_profile',
            'role_families': ['support specialist'],
            'fallback_queries': ['support specialist remote'],
            'hh_search_texts': ['support specialist'],
            'habr_search_texts': ['support specialist'],
            'required_patterns': [r'support specialist'],
            'candidate_bio': 'Handled support workflows.',
            'letter_signature': 'Alex',
        }
        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as fh:
            json.dump(custom, fh, ensure_ascii=False)
            temp_path = fh.name
        try:
            vp.apply_search_profile(temp_path)
            self.assertEqual(vp.HH_SEARCH_TEXTS, ['support specialist'])
            self.assertEqual(vp.HABR_SEARCH_TEXTS, ['support specialist'])
            self.assertEqual(vp.fallback_queries(1), ['support specialist remote'])
        finally:
            os.unlink(temp_path)
            vp.apply_search_profile(original)

    def test_run_pipeline_writes_health_report_on_zero_results(self):
        args = vp.parse_args.__globals__['argparse'].Namespace(
            dry_run=True,
            query_count=1,
            per_query=1,
            max_results=5,
            min_score=0,
            model='test-model',
            telegram_first=False,
            skip_hh=True,
            hh_per_text=1,
            notion_data_source_id='ds',
            notion_database_id='db',
            no_notify=True,
            telegram_chat_id='',
            tg_input=None,
        )
        with mock.patch.object(vp, 'generate_queries', return_value=['q']), \
             mock.patch.object(vp, 'build_candidates', return_value=[]):
            result = vp.run_pipeline(args)
        self.assertTrue(result['dry_run'])
        self.assertEqual(result['jobs'], [])
        self.assertIn('integration_status', result)
        self.assertIn('brave', result['integration_status'])

    def test_run_pipeline_telegram_first_skips_web_search(self):
        args = vp.parse_args.__globals__['argparse'].Namespace(
            dry_run=True,
            query_count=1,
            per_query=1,
            max_results=5,
            min_score=0,
            model='test-model',
            telegram_first=True,
            skip_hh=False,
            hh_per_text=1,
            notion_data_source_id='ds',
            notion_database_id='db',
            no_notify=True,
            telegram_chat_id='',
            tg_input=None,
        )
        with mock.patch.object(vp, 'generate_queries') as mocked_queries, \
             mock.patch.object(vp, 'build_candidates') as mocked_candidates:
            result = vp.run_pipeline(args)
        mocked_queries.assert_not_called()
        mocked_candidates.assert_not_called()
        self.assertEqual(result['integration_status']['brave']['state'], 'disabled')
        self.assertEqual(result['integration_status']['hh']['state'], 'disabled')


@unittest.skipUnless(os.environ.get('JOB_PIPELINE_RUN_LIVE_TESTS') == '1', 'live API tests disabled by default')
class TestLiveAPIs(unittest.TestCase):
    """Интеграционные тесты: живые API."""

    def test_hh_api_reachable(self):
        """hh.ru API отвечает."""
        url = 'https://api.hh.ru/vacancies?' + urllib.parse.urlencode({'text': 'QA engineer', 'area': 1, 'per_page': 1})
        req = urllib.request.Request(url, headers={
            'User-Agent': vp.USER_AGENT,
            'HH-User-Agent': 'JobPipeline/1.0 (contact@openclaw.local)',
            'Accept': 'application/json',
        })
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.loads(r.read())
            self.assertIn('items', data)
            self.assertIsInstance(data['items'], list)
        except urllib.error.HTTPError as e:
            self.skipTest(f'hh.ru заблокировал IP сервера: {e.code}')

    def test_notion_api_reachable(self):
        """Notion API доступен и ключ рабочий."""
        key = os.environ.get('NOTION_API_KEY', '')
        if not key:
            self.skipTest('NOTION_API_KEY не установлен')
        db_id = 'c820201f-500c-835b-8eb1-810efef94718'
        req = urllib.request.Request(
            f'https://api.notion.com/v1/databases/{db_id}',
            headers={'Authorization': f'Bearer {key}', 'Notion-Version': '2022-06-28'},
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read())
        self.assertEqual(data.get('object'), 'database')

    def test_openrouter_model_exists(self):
        """OpenRouter: модель google/gemma-4-31b-it:free существует."""
        key = os.environ.get('OPENROUTER_API_KEY', '')
        if not key:
            self.skipTest('OPENROUTER_API_KEY не установлен')
        req = urllib.request.Request(
            'https://openrouter.ai/api/v1/models',
            headers={'Authorization': f'Bearer {key}'},
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read())
        model_ids = [m['id'] for m in data.get('data', [])]
        self.assertIn('google/gemma-4-31b-it:free', model_ids)

    def test_brave_api_reachable(self):
        """Brave Search API отвечает."""
        key = os.environ.get('BRAVE_API_KEY', '')
        if not key:
            self.skipTest('BRAVE_API_KEY не установлен')
        url = 'https://api.search.brave.com/res/v1/web/search?' + urllib.parse.urlencode({'q': 'QA engineer', 'count': 1})
        req = urllib.request.Request(url, headers={'Accept': 'application/json', 'X-Subscription-Token': key})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.loads(r.read())
            self.assertIn('web', data)
        except urllib.error.HTTPError as e:
            if e.code == 402:
                self.skipTest('Brave API: план истёк (402 Payment Required)')
            raise


class TestPipelineDryRun(unittest.TestCase):
    """Dry-run pipeline: не пишет в Notion."""

    def test_dry_run_completes(self):
        """Pipeline запускается без ошибок в dry-run режиме."""
        import subprocess, sys
        result = subprocess.run(
            [sys.executable, 'vacancy_pipeline.py',
             '--dry-run', '--skip-hh', '--query-count', '1', '--per-query', '1',
             '--hh-per-text', '1', '--max-results', '3', '--min-score', '0',
             '--no-notify'],
            capture_output=True, text=True, timeout=120,
            cwd=os.path.dirname(os.path.abspath(__file__)),
        )
        self.assertEqual(result.returncode, 0, msg=f'STDERR: {result.stderr[-500:]}')
        # Pipeline выводит JSON в конце stdout (может быть многострочным)
        stdout = result.stdout.strip()
        # Найти последний JSON-блок: ищем последнее вхождение '{'
        start = stdout.rfind('\n{')
        json_str = stdout[start:].strip() if start >= 0 else stdout
        output = json.loads(json_str)
        self.assertTrue(output.get('dry_run'))
        self.assertIn('jobs', output)
        self.assertEqual(output['notion']['created'], 0)
        self.assertIn('integration_status', output)
        self.assertIn('llm', output['integration_status'])


class TestEntrypointDocs(unittest.TestCase):
    def test_root_wrapper_points_to_workspace_pipeline(self):
        root_wrapper = '/root/run_pipeline.sh'
        if not os.path.exists(root_wrapper):
            self.skipTest('root wrapper not present in this environment')
        with open(root_wrapper, 'r', encoding='utf-8') as fh:
            content = fh.read()
        self.assertIn('workspace/job_pipeline/run_pipeline.sh', content)

    def test_workspace_wrapper_defaults_to_core_high_signal(self):
        wrapper_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'run_pipeline.sh')
        with open(wrapper_path, 'r', encoding='utf-8') as fh:
            content = fh.read()
        self.assertIn('JOB_PIPELINE_TG_GROUP', content)
        self.assertIn('core-high-signal', content)
        self.assertIn('JOB_PIPELINE_DIRECT_SOURCES', content)
        self.assertIn('ingamejob,talanto,getmatch', content)
        self.assertIn('flru,freelancehunt,weblancer,qajobboard', content)
        self.assertIn('JOB_PIPELINE_DIRECT_SOURCE_LIMIT', content)
        self.assertIn(':-10', content)
        self.assertIn('JOB_PIPELINE_TG_MAX_AGE_HOURS', content)
        self.assertIn('flock -n 9', content)


if __name__ == '__main__':
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # Unit тесты
    suite.addTests(loader.loadTestsFromTestCase(TestUrlFilters))
    suite.addTests(loader.loadTestsFromTestCase(TestInferCompanyRole))
    suite.addTests(loader.loadTestsFromTestCase(TestHeuristicAnalysis))
    suite.addTests(loader.loadTestsFromTestCase(TestBuildProperties))
    suite.addTests(loader.loadTestsFromTestCase(TestFallbacks))

    # Интеграционные
    suite.addTests(loader.loadTestsFromTestCase(TestLiveAPIs))

    # Dry-run (самый долгий)
    suite.addTests(loader.loadTestsFromTestCase(TestPipelineDryRun))
    suite.addTests(loader.loadTestsFromTestCase(TestEntrypointDocs))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
