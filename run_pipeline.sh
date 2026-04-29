#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

TG_GROUP="${JOB_PIPELINE_TG_GROUP:-core-high-signal}"
TG_DAYS="${JOB_PIPELINE_TG_DAYS:-30}"
DIRECT_SOURCES="${JOB_PIPELINE_DIRECT_SOURCES:-ingamejob,talanto,getmatch,flru,freelancehunt,weblancer,qajobboard}"
DIRECT_SOURCE_LIMIT="${JOB_PIPELINE_DIRECT_SOURCE_LIMIT:-10}"
TG_MAX_AGE_HOURS="${JOB_PIPELINE_TG_MAX_AGE_HOURS:-168}"
LOCK_FILE="${JOB_PIPELINE_LOCK_FILE:-/tmp/job_pipeline.lock}"

exec 9>"$LOCK_FILE"
if ! flock -n 9; then
    echo "[run_pipeline] Другой запуск уже выполняется, пропускаем." >&2
    exit 0
fi

# 1. Собрать вакансии из Telegram за последние 30 дней
echo "[run_pipeline] Сбор Telegram вакансий (group=${TG_GROUP}, days=${TG_DAYS})..."
python3 tg_collector.py --group "${TG_GROUP}" --days "${TG_DAYS}" 2>&1

# Найти последний tg-*.json файл
TG_FILE=$(ls -t runs/tg-*.json 2>/dev/null | head -1)
TG_ARGS=()

if [ -n "$TG_FILE" ]; then
    TG_MTIME=$(stat -c %Y "$TG_FILE" 2>/dev/null || echo 0)
    NOW_TS=$(date +%s)
    TG_AGE_HOURS=$(( (NOW_TS - TG_MTIME) / 3600 ))
    if [ "$TG_AGE_HOURS" -le "$TG_MAX_AGE_HOURS" ]; then
        TG_ARGS=(--telegram-first --tg-input "$TG_FILE")
    else
        echo "[run_pipeline] TG-файл слишком старый (${TG_AGE_HOURS}ч), запуск без TG-input"
    fi
fi

# 2. Запустить основной pipeline
if [ "${#TG_ARGS[@]}" -gt 0 ]; then
    echo "[run_pipeline] Запуск pipeline с TG-данными: $TG_FILE"
    exec python3 "$SCRIPT_DIR/vacancy_pipeline.py" "${TG_ARGS[@]}" --direct-sources "$DIRECT_SOURCES" --direct-source-limit "$DIRECT_SOURCE_LIMIT" --max-results 50 "$@"
else
    echo "[run_pipeline] TG-файл не найден, запуск без TG"
    exec python3 "$SCRIPT_DIR/vacancy_pipeline.py" --direct-sources "$DIRECT_SOURCES" --direct-source-limit "$DIRECT_SOURCE_LIMIT" --max-results 50 "$@"
fi
