# Security Notes

This project uses external services and can process personal job-search data.

## Sensitive Data Classes

- API keys
- Telegram session files
- personal resumes
- candidate contact details
- generated cover letters and run artifacts
- SMTP credentials

## Safe Repository Policy

The public repository should contain:

- source code
- tests
- `.env.example`
- documentation
- sanitized profile example

The public repository should not contain:

- `.env`
- `runs/`
- `cron.log`
- `tg_sessions/`
- `tg_seen*.json`
- real resumes
- personal profile JSON

## Secret Handling

- Load secrets from environment variables only
- Never store real credentials in Markdown notes or example files
- If a secret has ever appeared in logs or tracked files, rotate it before publication
