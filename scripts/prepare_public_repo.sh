#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
OUT_DIR="${1:-$REPO_DIR/public_release/job_pipeline}"

mkdir -p "$OUT_DIR"
mkdir -p "$OUT_DIR/docs" "$OUT_DIR/profile" "$OUT_DIR/responders" "$OUT_DIR/scripts" "$OUT_DIR/search_profiles" "$OUT_DIR/.github/workflows"

find "$OUT_DIR" -mindepth 1 -maxdepth 1 ! -name '.git' -exec rm -rf {} +

copy_file() {
    local rel="$1"
    install -D -m 0644 "$REPO_DIR/$rel" "$OUT_DIR/$rel"
}

copy_exec() {
    local rel="$1"
    install -D -m 0755 "$REPO_DIR/$rel" "$OUT_DIR/$rel"
}

copy_file ".env.example"
copy_file ".gitignore"
copy_file "README.md"
copy_file "LICENSE"
copy_file "SECURITY.md"
copy_file "PUBLISHING_CHECKLIST.md"
copy_file "ALT_RU_SOURCES.md"
copy_file "requirements.txt"
copy_file "profile/profile.example.json"
copy_file "search_profiles/qa_manual_ru.json"
copy_file "search_profiles/generic_template.json"

copy_exec "run_pipeline.sh"
copy_exec "vacancy_pipeline.py"
copy_exec "tg_collector.py"
copy_exec "auto_responder.py"
copy_exec "scripts/prepare_public_repo.sh"

copy_file "test_pipeline.py"

for rel in \
    "docs/SETUP.md" \
    "docs/CONFIGURATION.md" \
    "docs/RUNNING.md" \
    "docs/PORTABILITY.md" \
    "docs/ARCHITECTURE.md" \
    "docs/TROUBLESHOOTING.md" \
    "docs/GITHUB_PUBLISHING.md" \
    "docs/SHARE_KIT.md" \
    ".github/workflows/tests.yml"
do
    copy_file "$rel"
done

for rel in \
    "responders/__init__.py" \
    "responders/base.py" \
    "responders/email_responder.py" \
    "responders/telegram_responder.py" \
    "responders/manual_queue.py" \
    "responders/ashby_responder.py" \
    "responders/greenhouse_responder.py" \
    "responders/lever_responder.py"
do
    copy_file "$rel"
done

cat <<EOF
Public repo snapshot prepared at:
  $OUT_DIR

Next steps:
  cd "$OUT_DIR"
  git init
  git add .
  git status --short
EOF
