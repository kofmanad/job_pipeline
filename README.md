# Job Pipeline

[![tests](https://github.com/kofmanad/job_pipeline/actions/workflows/tests.yml/badge.svg)](https://github.com/kofmanad/job_pipeline/actions/workflows/tests.yml)

`job_pipeline` is a profile-driven Python pipeline for collecting vacancies from multiple sources, enriching them with LLM-assisted analysis, and optionally syncing curated results to Notion.

It is designed for personal job-search automation, but the repository is structured so the core pipeline can be reused for different job families by swapping the search profile JSON.

## Why This Project Exists

Most job-search automation tools are either:

- too generic to be useful for a real target role
- too hardcoded to a single person or profession
- too fragile to reuse outside the original environment

This repository is built around a middle ground:

- reusable engine
- configurable search profiles
- strong local-first privacy model
- practical integrations for real job search workflows

## Use Cases

- personal job search with Telegram-first vacancy discovery
- profession-specific vacancy collection using a custom search profile
- LLM-assisted triage of large vacancy streams
- generating first-draft tailored cover letters
- syncing a curated shortlist into Notion
- adapting the same engine for QA, support, operations, analysis, or other roles

## Features

- Collects vacancies from multiple channels:
  - Telegram channels
  - hh.ru
  - Habr Career
  - direct source pages and job boards
  - optional web search sources
- Performs vacancy normalization and deduplication
- Scores jobs against an active candidate/search profile
- Uses LLM analysis for:
  - deeper vacancy evaluation
  - tailored cover letter generation
  - fallback-safe summaries when the model is unavailable
- Can sync results into Notion
- Stores diagnostic run artifacts locally for debugging

## Profile-Driven Design

The repository now supports reusable search profiles.

Bundled examples:

- `search_profiles/qa_manual_ru.json` — the current working QA-focused example
- `search_profiles/generic_template.json` — template for adapting the pipeline to any profession

The default bundled runtime profile is still the QA example so existing local behavior does not break, but the engine itself is no longer QA-only.

## Reuse Model

To adapt the project to another profession:

1. copy `search_profiles/generic_template.json`
2. define target roles, preferences, and avoid patterns
3. replace the candidate background
4. tune source priority and native search texts
5. run dry-run first and tighten filters iteratively

## Current Bundled Example Profile

- junior to middle QA roles
- manual QA / UAT / QA analyst / product QA adjacent roles
- remote-first opportunities
- worldwide search with Russian-language priority
- Russian-speaking freelance and contract-friendly sources

## Repository Layout

```text
job_pipeline/
├── vacancy_pipeline.py      # main collection, analysis, sync pipeline
├── tg_collector.py          # Telegram vacancy collector
├── run_pipeline.sh          # shell wrapper for cron/manual runs
├── auto_responder.py        # optional responder / apply helpers
├── responders/              # ATS / email responder integrations
├── profile/                 # local candidate profile and resumes
├── search_profiles/         # reusable search-profile JSON files
├── runs/                    # local run artifacts (ignored by git)
├── .env.example             # safe environment template
├── SECURITY.md              # publication and secret-handling notes
└── PUBLISHING_CHECKLIST.md  # pre-GitHub checklist
```

## Quick Start

1. Create a local env file from the template.
2. Fill in only the providers you plan to use.
3. Create your private candidate profile from the example file.
4. Run a dry run first.

```bash
cd job_pipeline
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
cp profile/profile.example.json profile/profile.json
python3 vacancy_pipeline.py --dry-run
```

If you prefer the shell wrapper:

```bash
./run_pipeline.sh --dry-run
./run_pipeline.sh
```

## Environment

Required providers depend on which integrations you enable.

Typical variables:

- `OPENROUTER_API_KEY` for LLM analysis and cover letters
- `NOTION_API_KEY` for Notion sync
- `BRAVE_API_KEY` for optional web search expansion
- `TG_API_ID`, `TG_API_HASH`, `TG_PHONE` for Telegram collection
- `JOB_PIPELINE_PROFILE_FILE` for selecting the active search profile

Important runtime overrides:

- `JOB_PIPELINE_MODEL`
- `JOB_PIPELINE_NOTION_DATA_SOURCE_ID`
- `JOB_PIPELINE_NOTION_DATABASE_ID`
- `JOB_PIPELINE_RUN_LIVE_TESTS=1`
- `JOB_PIPELINE_DIRECT_SOURCES`

Use `.env.example` as the canonical template.

## Detailed Documentation

- [docs/SETUP.md](docs/SETUP.md) — full installation from zero
- [docs/CONFIGURATION.md](docs/CONFIGURATION.md) — environment variables and profile setup
- [docs/RUNNING.md](docs/RUNNING.md) — manual runs, cron, and operational modes
- [docs/PORTABILITY.md](docs/PORTABILITY.md) — how to run the project outside OpenClaw
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — how the pipeline is structured internally
- [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) — common setup and runtime fixes
- [docs/GITHUB_PUBLISHING.md](docs/GITHUB_PUBLISHING.md) — safest first-time GitHub publication flow
- [docs/SHARE_KIT.md](docs/SHARE_KIT.md) — About text, topics, and ready-to-post share copy

## Privacy And Safe Publishing

This repository is intended to be publishable, but your local setup is not.

Before pushing to GitHub:

- do not commit `.env`
- do not commit `profile/profile.json`
- do not commit resumes from `profile/*.pdf`
- do not commit `runs/`, `tg_sessions/`, logs, or local Telegram state
- review [SECURITY.md](SECURITY.md)
- run the checklist in [PUBLISHING_CHECKLIST.md](PUBLISHING_CHECKLIST.md)

## Stability Model

- LLM failures are non-fatal; analysis can fall back to heuristics
- source failures are tracked separately in `integration_status`
- dry-run still writes diagnostic `run-*.json` files
- Notion sync is best-effort per vacancy

## Testing

```bash
python3 -m unittest -v test_pipeline.py
```

Some live integration tests are skipped unless the required API keys are present.

## Public Release Helper

To prepare a sanitized GitHub-ready copy:

```bash
./scripts/prepare_public_repo.sh
```

This creates a clean export under `public_release/job_pipeline` that excludes local secrets and operator-only state.

## Notes

- The repository does not ship personal credentials or a working personal profile
- local cron setup, private project memory, and run artifacts are intentionally excluded from the public version
- MIT license is included for reuse and adaptation
