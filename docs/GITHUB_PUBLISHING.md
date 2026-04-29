# GitHub Publishing Guide For First-Time Users

This guide is intentionally beginner-friendly.

## Goal

Publish the project without leaking:

- API keys
- Telegram sessions
- resumes
- profile/contact information
- logs
- run artifacts

## Safest Strategy

Do not publish directly from your working folder.

Instead:

1. create a sanitized export
2. inspect that export
3. create a brand-new GitHub repo
4. push only the sanitized export

## 1. Build A Safe Public Copy

From the project root:

```bash
./scripts/prepare_public_repo.sh
```

This creates:

```text
public_release/job_pipeline
```

That folder contains only the files intended for public release.

## 2. Inspect The Export

```bash
cd public_release/job_pipeline
find . -maxdepth 3 -type f | sort
```

You should see code, docs, examples, tests, and workflow files.

You should not see:

- `.env`
- `profile/profile.json`
- resumes
- `runs/`
- `tg_sessions/`
- `cron.log`
- `tg_seen.json`

## 3. Create A New GitHub Repository

On GitHub:

1. Log in
2. Click `New repository`
3. Choose a repository name
4. Keep it empty for now
5. Do not add a README there, because this project already has one
6. Choose a license only if you understand which one you want

## 4. Initialize Git Locally

Inside the sanitized export:

```bash
git init
git add .
git commit -m "Initial public release"
```

## 5. Connect To GitHub

Replace the URL below with your real repository URL:

```bash
git branch -M main
git remote add origin https://github.com/<your-user>/<your-repo>.git
git push -u origin main
```

## 6. Verify On GitHub

After the push:

1. open the repository in the browser
2. confirm the README renders correctly
3. confirm no private files are present
4. open the `Actions` tab and check that tests run

## 7. If You Need To Update The Public Repo Later

Repeat the same flow:

1. update the working project
2. regenerate `public_release/job_pipeline`
3. review changes
4. commit and push from the sanitized export

## 8. Very Important Rule

Do not turn your private working directory into the GitHub repo unless you are already comfortable with Git hygiene.

For a first publication, using the sanitized export is much safer.
