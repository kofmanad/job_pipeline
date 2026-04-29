# Running Outside OpenClaw

Yes, the project can run outside OpenClaw.

Earlier versions assumed the code lived under `/root/.openclaw/workspace/job_pipeline`. The repository is now adjusted so that the main scripts work as a normal standalone project.

## What Was Changed

The following parts are now portable:

- `run_pipeline.sh` resolves its own directory dynamically
- `vacancy_pipeline.py` can load `.env` from the repo itself
- `tg_collector.py` can load `.env` from the repo itself
- `auto_responder.py` can load `.env` from the repo itself

## Standard Standalone Layout

Recommended structure:

```text
job_pipeline/
├── .env
├── profile/
│   ├── profile.json
│   ├── resume_ru.pdf
│   └── resume_en.pdf
├── search_profiles/
│   └── my_profile.json
├── runs/
├── tg_sessions/
├── run_pipeline.sh
├── vacancy_pipeline.py
└── tg_collector.py
```

## Standalone Linux Setup

```bash
git clone <your-repo-url> job_pipeline
cd job_pipeline
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
cp profile/profile.example.json profile/profile.json
./run_pipeline.sh --dry-run
```

## Standalone Server Setup

Good fit for:

- VPS
- home server
- CI runner with secrets

Recommendations:

- keep secrets in `.env`
- keep logs outside the repo when possible
- use cron or systemd timers for scheduling
- back up only code and docs, not secrets or Telegram sessions

## OpenClaw-Specific Notes

If you still run inside OpenClaw, the project continues to work there too.

The env loading logic still supports:

- workspace parent `.env`
- explicitly provided env file via `JOB_PIPELINE_ENV_FILE`

So you do not lose the current workflow by making the repo portable.
