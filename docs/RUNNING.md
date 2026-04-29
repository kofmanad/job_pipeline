# Running Guide

This project can be run in several modes depending on your goals.

## 1. Direct Pipeline Run

```bash
python3 vacancy_pipeline.py --dry-run
python3 vacancy_pipeline.py
```

Use this when you want full control over CLI flags.

To override the active profile at runtime:

```bash
python3 vacancy_pipeline.py --profile-file search_profiles/my_profile.json --dry-run
```

## 2. Wrapper Run

```bash
./run_pipeline.sh --dry-run
./run_pipeline.sh
```

The wrapper does two things:

1. Collects Telegram vacancies first
2. Starts the main pipeline with the latest fresh Telegram artifact

This is the recommended operational entrypoint.

## 3. Telegram Collector Only

Examples:

```bash
python3 tg_collector.py --auth
python3 tg_collector.py --group core-high-signal
python3 tg_collector.py --group high-signal --days 14
```

Use this when:

- you want to verify Telegram access
- you want to inspect raw Telegram vacancy output
- you want Telegram artifacts without a full pipeline run

## 4. Auto-Responder

Examples:

```bash
python3 auto_responder.py --dry-run
python3 auto_responder.py --min-score 70 --limit 10
```

Use this only after you understand the apply flow and your Notion schema.

## 5. Cron Example

Run every 2 hours:

```cron
0 */2 * * * /bin/bash /path/to/job_pipeline/run_pipeline.sh >> /path/to/job_pipeline/cron.log 2>&1
```

Recommendations:

- always use the wrapper path explicitly
- redirect logs to a file outside version control
- keep `.env` on the same machine

## 6. Common Operational Modes

### Telegram-first, minimal search

```bash
./run_pipeline.sh --dry-run
```

### No web search

```bash
python3 vacancy_pipeline.py --telegram-first --direct-sources '' --skip-hh --dry-run
```

### Diagnostics only

```bash
python3 vacancy_pipeline.py --dry-run --no-notify
```

## 7. Run Artifacts

The project writes local diagnostic files into `runs/`.

Examples:

- `run-*.json`
- `tg-*.json`

These are useful for debugging but should not be committed to Git.
