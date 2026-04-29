# Architecture Overview

This document explains the moving parts of the project at a high level.

## Main Flow

The standard operational path is:

1. collect Telegram vacancies
2. gather direct-source and optional search-source vacancies
3. normalize and deduplicate items
4. fetch and analyze vacancy pages
5. score fit for the active search profile
6. generate structured notes and cover letters
7. optionally sync results to Notion
8. write local run artifacts for debugging

## Main Files

### `vacancy_pipeline.py`

The central script.

Responsibilities:

- load configuration
- generate or fall back to search queries
- query sources
- fetch vacancy pages
- analyze and score jobs
- prepare Notion payloads
- write diagnostic output
- load the active search profile

### `tg_collector.py`

Telegram-specific collector.

Responsibilities:

- connect to Telegram through Telethon
- read messages from configured channels
- filter likely vacancy posts
- extract direct vacancy URLs when possible
- write `tg-*.json` artifacts

### `run_pipeline.sh`

Operational wrapper.

Responsibilities:

- set defaults
- lock against concurrent runs
- run Telegram collection first
- feed the newest Telegram artifact into the main pipeline

### `auto_responder.py`

Optional automation layer for applying or preparing responses from Notion records.

## Data Model

At a high level, each vacancy record contains fields such as:

- company
- role
- source
- url
- notes
- cover_letter
- location
- remote
- russian_language
- match_score

## External Integrations

### OpenRouter

Used for:

- vacancy analysis
- structured evaluation
- tailored cover letter generation

### Telegram API

Used for:

- vacancy collection from channels
- optional recruiter DM workflows

### Notion API

Used for:

- storing and updating curated vacancies

### Brave Search

Used for:

- optional web search expansion

This integration is helpful but not mandatory for a Telegram-first workflow.

## Local State

The project stores operational state locally in files that should remain private:

- `runs/`
- `tg_sessions/`
- `tg_seen.json`
- `tg_seen_monitor.json`
- `.env`
- `profile/profile.json`

## Safety Model

The project is intentionally designed so partial outages do not fully stop useful work.

Examples:

- if the LLM fails, heuristics can still score jobs
- if Brave fails, direct sources and Telegram can still work
- if Notion fails, a dry-run or local artifact can still be produced
