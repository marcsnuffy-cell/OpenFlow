# Node Reference

OpenFlow ships with 39 built-in nodes plus 1 example extension node (40 total). Every node listed here is implemented and tested.

## Triggers
- `trigger.manual` — Manual execution with optional default JSON payload.
- `trigger.cron` — Standard 5-field cron schedule (APScheduler).
- `trigger.interval` — Fixed interval in seconds (minimum 5s).
- `trigger.webhook` — HTTP ingress at `/api/webhooks/<path>` with optional Bearer or HMAC-SHA256 authentication.

## Logic
- `logic.if_else` — Conditional routing (`true` / `false` handles).
- `logic.switch` — Multi-way routing (`case_1`, `case_2`, `case_3`, `default`).
- `logic.filter` — Filter array elements by field & operator.
- `logic.merge` — Merge multiple incoming branches.
- `logic.delay` — Non-blocking async delay (up to 300s).
- `logic.loop` — Bounded array iteration with per-item `$item` / `$index` expression evaluation.
- `logic.transform` — JSON object mapping with `{{ ... }}` templates.
- `logic.stop` — Clean early termination or explicit failure.
- `logic.error_handler` — Wired via `error` handle to capture and recover from upstream node failures.

## Data
- `data.json_parse`, `data.csv_read`, `data.csv_write`, `data.text_format`, `data.regex`, `data.datetime`, `data.aggregate`, `data.deduplicate`, `data.set_variable`, `data.sqlite_query`.

## Network
- `network.http_request` (SSRF-protected), `network.webhook_response`, `network.rss_reader`, `network.download_file`.

## Productivity
- `productivity.discord_webhook`, `productivity.slack_webhook`, `productivity.telegram_send`, `productivity.smtp_email`, `productivity.github_api`.

## Local File Automation (Sandboxed)
- `file.read`, `file.write`, `file.manage` (copy/move/rename), `file.organize` (with dry-run preview), `file.zip` (compress & Zip-Slip-safe extract).

## Optional AI
- `ai.ollama` — Local Ollama `/api/generate` (no cloud account required).
- `ai.openai_compatible` — Any OpenAI-compatible `/chat/completions` server (local or remote).
