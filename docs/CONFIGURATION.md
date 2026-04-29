# Configuration Guide

This project is configured through two private local files:

- `.env`
- `profile/profile.json`

And one profile-driven public configuration file:

- `search_profiles/<your_profile>.json`

Neither file should be committed to Git.

## 1. `.env` Variables

Start from `.env.example`.

### LLM

- `OPENROUTER_API_KEY`
- `JOB_PIPELINE_MODEL`

Used for:

- deeper vacancy analysis
- structured notes
- tailored cover letter generation

### Search Profile

- `JOB_PIPELINE_PROFILE_FILE`

Used for:

- target job families
- fallback queries
- native hh/habr search texts
- scoring patterns
- source priority
- candidate background used in cover letter generation

### Notion

- `NOTION_API_KEY`
- `JOB_PIPELINE_NOTION_DATA_SOURCE_ID`
- `JOB_PIPELINE_NOTION_DATABASE_ID`

Used for:

- creating and updating vacancy records

### Brave Search

- `BRAVE_API_KEY`

Used for:

- optional web search expansion

This is not required if you mainly work from Telegram and direct sources.

### Telegram

- `TG_API_ID`
- `TG_API_HASH`
- `TG_PHONE`
- `JOB_PIPELINE_TG_GROUP`
- `JOB_PIPELINE_TG_DAYS`
- `JOB_PIPELINE_TG_MAX_AGE_HOURS`

Used for:

- Telegram vacancy collection
- Telegram-first pipeline runs

### Direct Sources

- `JOB_PIPELINE_DIRECT_SOURCES`
- `JOB_PIPELINE_DIRECT_SOURCE_LIMIT`

Used for:

- controlling direct job-board crawling

### Optional Auto-Responder

- `CAREER_EMAIL`
- `CAREER_SMTP_HOST`
- `CAREER_SMTP_PORT`
- `CAREER_SMTP_PASSWORD`

Used for:

- email-based application flows

## 2. `profile/profile.json`

Start from `profile/profile.example.json`.

This file contains local candidate data such as:

- display name
- resume file paths
- optional phone/linkedin
- daily limits for auto-apply
- minimum score thresholds

Recommended rules:

- keep real name and contact info only in your local file
- keep resume file names generic
- do not store any passwords here

## 3. Search Profile JSON

Start from:

- `search_profiles/qa_manual_ru.json` if you want the current QA example
- `search_profiles/generic_template.json` if you want to adapt the engine to another profession

This file controls the actual search behavior.

Important sections:

- `role_families`
- `preferences`
- `avoid`
- `fallback_queries`
- `hh_search_texts`
- `habr_search_texts`
- `required_patterns`
- `source_priority`
- `candidate_bio`

## 4. Environment File Resolution

The project now checks env files in this order:

1. `JOB_PIPELINE_ENV_FILE` if explicitly set
2. repo-local `.env`
3. parent workspace `.env`
4. current working directory `.env`

This means the project can run both:

- inside the original OpenClaw workspace
- as a normal standalone GitHub repo

## 5. Recommended Safe Config Patterns

### Private local-only setup

Store `.env`, resumes, Telegram sessions, and profile data only on your machine.

### Server setup

Keep `.env` on the server and deploy the code separately from secrets.

### Multi-user reuse

If multiple users want to reuse the repo:

- each user creates their own `.env`
- each user creates their own `profile/profile.json`
- no personal files are shared through Git
