# Setup Guide

This guide assumes you are starting from a fresh clone of the repository.

## 1. Requirements

- Python 3.11 or newer
- `pip`
- access to the external services you plan to use:
  - OpenRouter for LLM analysis
  - Telegram API for Telegram collection
  - Notion API for syncing
  - Brave API for optional web search

## 2. Clone The Repository

```bash
git clone <your-repo-url> job_pipeline
cd job_pipeline
```

## 3. Create A Virtual Environment

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Windows PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 4. Create Your Local Config

```bash
cp .env.example .env
cp profile/profile.example.json profile/profile.json
```

You must edit both files before a real run.

If you want a profile other than the bundled QA example, also copy and customize:

```bash
cp search_profiles/generic_template.json search_profiles/my_profile.json
```

Then set `JOB_PIPELINE_PROFILE_FILE=search_profiles/my_profile.json` in `.env`.

## 5. Minimal Working Modes

### Mode A: Local dry-run only

Good for checking that the pipeline starts and writes diagnostics.

Required:

- no external keys required if you only want code-path verification

Command:

```bash
python3 vacancy_pipeline.py --dry-run --skip-hh --no-notify
```

### Mode B: LLM analysis without Notion sync

Required:

- `OPENROUTER_API_KEY`
- a valid search profile JSON

Command:

```bash
python3 vacancy_pipeline.py --dry-run
```

### Mode C: Telegram + LLM

Required:

- `OPENROUTER_API_KEY`
- `TG_API_ID`
- `TG_API_HASH`
- `TG_PHONE`

First authorize Telegram:

```bash
python3 tg_collector.py --auth
```

Then run:

```bash
./run_pipeline.sh --dry-run
```

### Mode D: Full pipeline with Notion sync

Required:

- `OPENROUTER_API_KEY`
- `NOTION_API_KEY`
- `JOB_PIPELINE_NOTION_DATA_SOURCE_ID`
- `JOB_PIPELINE_NOTION_DATABASE_ID`
- optional Telegram and Brave settings

Command:

```bash
./run_pipeline.sh
```

## 6. Verify The Installation

Run tests:

```bash
python3 -m unittest -v test_pipeline.py
```

Run a dry-run:

```bash
./run_pipeline.sh --dry-run
```

Expected result:

- JSON output at the end of stdout
- a new `runs/run-*.json` file
- no secrets printed to the terminal

## 7. First Safe Production Rollout

Recommended sequence:

1. Run unit tests.
2. Run `vacancy_pipeline.py --dry-run`.
3. Run `tg_collector.py --auth` if you will use Telegram.
4. Run `./run_pipeline.sh --dry-run`.
5. Only after that run `./run_pipeline.sh`.
