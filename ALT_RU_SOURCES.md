# Alternative Russian-Language Vacancy Sources For The Bundled QA Example

## Goal
Sources for Russian-language QA vacancies that do not depend on:
- LLM availability
- Brave Search
- hh.ru API
- Habr Career API

The current stable production baseline is Telegram-first. This file lists the
next layers worth integrating with minimal dependence on providers that are
often blocked or rate-limited.

## Priority Order

### 1. Telegram channels
Best current source for this project.

Recommended groups in `tg_collector.py`:
- `core-high-signal`
- `high-signal`

Why:
- already integrated
- stable on this server
- no LLM required
- direct access to Russian-speaking QA communities

## 2. Direct vacancy pages discovered from Telegram posts
Telegram posts often link to public vacancy pages on:
- `ingamejob.com`
- `talanto.work`
- `getmatch.ru`
- `geekjob.ru`
- company ATS pages

Why:
- often reachable directly even when search providers are degraded
- can be parsed from Telegram without global web search
- useful as a second-stage enrichment source

Suggested implementation path:
- keep collecting raw links from Telegram
- classify target domains
- add per-domain lightweight fetchers for high-value domains

Status:
- direct-source sitemap crawling is now supported in the pipeline for:
  - `ingamejob`
  - `talanto`
  - `getmatch`
  - `geekjob`
  - `grintern`
- wrapper defaults can be controlled through:
  - `JOB_PIPELINE_DIRECT_SOURCES`
  - `JOB_PIPELINE_DIRECT_SOURCE_LIMIT`

## 3. Public Russian-language niche job boards
Good candidates for direct parsing or periodic seed crawling:
- `getmatch.ru`
- `geekjob.ru`
- `ingamejob.com`
- `talanto.work`
- `grintern.ru` for internships/junior opportunities

Why:
- closer to direct vacancy pages than generic search
- more QA-relevant than broad aggregators
- better fit for junior/manual signals than enterprise-heavy boards

## 4. Company career pages from known employers
Build a curated list of employers with recurring Russian-speaking QA hiring.

Examples of patterns:
- product companies with public careers pages
- outsourcing companies that post QA openings regularly
- gaming/mobile companies

Why:
- less likely to disappear than Telegram usernames
- direct source of truth
- easy to deduplicate by canonical vacancy URL

Suggested strategy:
- maintain a small config of trusted employers
- poll known career URLs periodically

## 5. Alternative social channels
Not primary, but can be useful later:
- `max.ru` links appearing inside Telegram posts
- LinkedIn post links embedded in Telegram posts
- VC / community posts that contain direct hiring contacts

Why:
- can surface jobs before they hit classical boards
- useful only as direct links, not as a search platform

## Recommended near-term roadmap

### Phase A
Keep Telegram-first as the main production source.

### Phase B
Add direct parsers for domains already present in Telegram output:
- `ingamejob.com`
- `talanto.work`
- `getmatch.ru`
- `geekjob.ru`

### Phase C
Add a curated employer-careers source list.

### Phase D
Only then consider broader non-Telegram crawling.

## What to avoid as a core dependency
- global search engines
- fragile unofficial scrapers for blocked aggregators
- sources that require browser automation just to list vacancies
- anything that needs LLM to discover URLs in the first place

## Current recommendation
For this server and this pipeline:
- primary source: `Telegram core-high-signal`
- secondary source: direct vacancy URLs extracted from Telegram posts
- tertiary source: curated direct job boards (`getmatch`, `geekjob`, `ingamejob`, `talanto`)

## Immediate production posture
- default collection group: `core-high-signal`
- expanded collection group: `high-signal`
- do not use `all` as the default in production, because it adds dead usernames and noisy chat traffic
- keep Telegram posts as the discovery layer, but prefer direct vacancy URLs from post bodies during analysis and Notion sync
