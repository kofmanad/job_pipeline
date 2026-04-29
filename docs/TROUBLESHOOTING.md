# Troubleshooting

This guide covers the most common setup and runtime problems.

## 1. `TG_PHONE not set`

Cause:

- Telegram auth was requested, but your `.env` does not contain `TG_PHONE`

Fix:

- add `TG_PHONE` to `.env`
- run `python3 tg_collector.py --auth` again

## 2. `NOTION_API_KEY missing`

Cause:

- you started a non-dry run without a Notion key

Fix:

- either add `NOTION_API_KEY`
- or run with `--dry-run`

## 3. LLM returns fallback or low-quality output

Cause:

- OpenRouter key missing
- provider error
- quota issue

Fix:

- verify `OPENROUTER_API_KEY`
- verify `JOB_PIPELINE_MODEL`
- inspect `integration_status.llm` in the run artifact

## 4. Telegram session issues

Symptoms:

- re-auth loops
- locked session file
- collection stops unexpectedly

Fix:

- stop concurrent Telegram runs
- inspect `tg_sessions/`
- re-run `python3 tg_collector.py --auth`

## 5. No vacancies found

Possible causes:

- no new Telegram vacancies in the selected window
- direct sources returned nothing
- search provider degraded
- overly strict filtering
- profile patterns are too narrow for the target profession

Check:

- latest `tg-*.json`
- latest `run-*.json`
- `integration_status` in the output
- the active `JOB_PIPELINE_PROFILE_FILE`

## 6. GitHub Actions tests fail

Possible causes:

- missing dependency in `requirements.txt`
- environment-specific assumption in a test

Fix:

- run `python3 -m unittest -v test_pipeline.py` locally
- compare local and CI output

## 7. Project works in OpenClaw but not outside it

Check:

- `.env` is present in the repo root
- `profile/profile.json` exists locally
- virtualenv is activated
- `pip install -r requirements.txt` was run
- you are using `./run_pipeline.sh` from inside the repo
