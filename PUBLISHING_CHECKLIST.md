# Publishing Checklist

Use this checklist before pushing the repository to GitHub.

## 1. Secrets

- Do not commit any real `.env` file
- Do not commit API keys
- Do not commit SMTP credentials
- Do not commit Telegram sessions
- Rotate any secret that was ever stored in tracked files or logs

## 2. Personal Data

- Do not commit real resumes
- Do not commit `profile/profile.json` with your real name or contact data
- Do not commit logs containing emails, phone numbers, or response payloads
- Do not commit run artifacts with generated cover letters if they contain personal details

## 3. Generated Files

- Keep `runs/` out of Git
- Keep `cron.log` out of Git
- Keep `tg_seen*.json` out of Git
- Keep `tg_sessions/` out of Git
- Keep `__pycache__/` out of Git

## 4. Code Review For Publication

- Search for hardcoded secrets:
  - `sk-`
  - `AIza`
  - `NOTION_API_KEY`
  - `BRAVE_API_KEY`
  - `OPENROUTER_API_KEY`
- Search for personal contact data:
  - phone numbers
  - emails
  - surnames / usernames
- Search for local absolute paths that should not be public

## 5. GitHub Readiness

- Confirm `README.md` explains setup using `.env.example`
- Confirm `.gitignore` excludes local state and artifacts
- Add a license if you want the repo to be reusable
- Decide whether to keep `PROJECT_MEMORY/` fully public or operator-only

## 6. Final Safe Commands

Recommended final checks:

```bash
git status --short
rg -n --hidden "sk-|AIza|NOTION_API_KEY|BRAVE_API_KEY|OPENROUTER_API_KEY|TG_API_HASH|TG_PHONE|@gmail|@outlook|[0-9]{10,}" .
```
