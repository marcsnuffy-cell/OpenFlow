# OpenFlow

**Automate anything. Own everything. No mandatory subscriptions.**

> **Working Title Notice:** Several unrelated projects already use the name "OpenFlow" (including the SDN protocol and other automation repositories). `OpenFlow` is used here as a working title prior to a public naming audit and final brand selection.

OpenFlow is a lightweight, local-first, privacy-first, open-source workflow automation platform designed for individuals, developers, freelancers, and small businesses. It runs directly on ordinary consumer hardware (Windows, Linux, and macOS) without requiring Docker, Redis, dedicated GPUs, cloud accounts, or paid APIs.

## Core Principles

- **Local-first & private:** Your workflows, execution history, variables, and encrypted credentials stay on your machine in SQLite (WAL mode).
- **Lightweight:** Single Python/FastAPI backend + static React/Vite frontend. No message broker or container runtime required.
- **No artificial paywalls:** Core automation features remain free and open source under the MIT license.
- **Security by default:** Localhost-only binding by default, encrypted credential vault with redaction, safe expression evaluator (no `eval()`), SSRF protection on HTTP requests, and sandboxed local file path enforcement.

## Implemented Capabilities (v0.1.0)

- **Visual Workflow Studio:** Drag-and-drop React Flow canvas with pan/zoom, minimap, grid snapping, multi-select, copy/paste, undo/redo, node search, auto-layout, inline graph validation (including cycle detection), node configuration inspector, single-node testing, live execution status, and JSON import/export with schema versioning.
- **Execution Engine:** Independent Python DAG execution engine supporting manual triggers, cron/interval schedules (APScheduler), and webhook triggers; sequential & parallel branching; conditional routing (`If/Else`, `Switch`, `Filter`); controlled loops; configurable timeouts, retries with exponential backoff, cancellation, concurrency limits, and crash recovery for interrupted runs.
- **Built-in Node Catalogue:**
  - **Triggers:** Manual Trigger, Cron Scheduler, Interval Scheduler, Webhook Trigger.
  - **Logic:** If / Else, Switch, Filter, Merge, Delay, Loop, Transform, Stop Workflow, Error Handler.
  - **Data:** JSON Parser, CSV Reader, CSV Writer, Text Formatter, Regex Processor, Date & Time, Data Aggregator, Data Deduplicator, Set Variable, SQLite Query.
  - **Network:** HTTP Request, Webhook Response, RSS Reader, Download File.
  - **Productivity:** Discord Webhook, Slack Webhook, Telegram Bot API, SMTP Email, GitHub API.
  - **Local Automation:** Read File, Write File, List / Organize Files, Copy / Move / Rename File, Compress / Extract ZIP.
  - **Optional AI:** Ollama / OpenAI-compatible HTTP endpoint (completely optional; requires no API key when using local Ollama).
- **Encrypted Credential Vault:** Fernet (AES-128-CBC + HMAC-SHA256) authenticated encryption with optional OS keyring storage and automatic redaction in logs and workflow exports.
- **Variables & Safe Expressions:** Global and workflow-scoped variables with `{{ $node.output.field }}` and `{{ $vars.key }}` interpolation evaluated via an AST-restricted evaluator (no arbitrary Python code execution).
- **Working Templates:** Verified, importable workflow templates built exclusively from implemented nodes.
- **Extension SDK:** Python SDK (`packages/extension-sdk`) with declarative schemas, permission declarations, and an included working example extension.

## Quick Start

### Prerequisites

- Python 3.11+ (with `uv` or `pip`)
- Node.js 20+ and npm 10+

### Option 1: Startup Scripts

**Windows (PowerShell):**
```powershell
.\scripts\dev.ps1
```

**Linux / macOS:**
```bash
chmod +x scripts/dev.sh
./scripts/dev.sh
```

### Option 2: Manual Startup

**1. Start the Backend API (defaults to `http://127.0.0.1:8000`):**
```bash
cd apps/api
uv sync
uv run alembic upgrade head
uv run uvicorn openflow.main:app --host 127.0.0.1 --port 8000 --reload
```

**2. Start the Frontend (defaults to `http://127.0.0.1:5173`):**
```bash
cd apps/web
npm install
npm run dev
```

Open `http://127.0.0.1:5173` in your browser.

## Repository Structure

```text
apps/
  api/                  # FastAPI backend, execution engine, scheduler, vault, SQLite/Alembic
  web/                  # React + TypeScript + Vite + Tailwind + React Flow studio
packages/
  extension-sdk/        # Python SDK for authoring custom OpenFlow nodes
extensions/
  example-text-stats/   # Example extension using the SDK with declared permissions
templates/              # Verified, importable JSON workflow templates
docs/                   # Installation, security model, node reference, API, extension guides
scripts/                # Cross-platform local dev, test, and backup scripts
benchmarks/             # Reproducible memory & execution benchmark scripts
tests/                  # End-to-end and cross-component test suites
```

## Documentation

- [Architecture](ARCHITECTURE.md)
- [Quick Start & Platform Installation](docs/installation.md)
- [First Workflow Tutorial](docs/first-workflow.md)
- [Node Reference](docs/node-reference.md)
- [Security Model](docs/security.md)
- [Extension Development](docs/extensions.md)
- [Backup, Recovery & Upgrades](docs/operations.md)
- [Known Limitations](docs/limitations.md)
- [Roadmap](ROADMAP.md)

## Testing & Verification

```bash
# Backend unit, integration, security, and recovery tests
cd apps/api
uv run pytest

# Backend linting
uv run ruff check .

# Frontend unit tests, typechecking, and lint
cd apps/web
npm run typecheck
npm run lint
npm test
npm run build
```

## Contributing & Sponsorship

Contributions, bug reports, documentation improvements, and new nodes are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

OpenFlow's core functionality is free and open source under the MIT license. Community sponsorship helps sustain ongoing maintenance, security work, and cross-platform testing without locking essential features behind paywalls. See [SPONSORS.md](SPONSORS.md) for our sponsorship policy and how to activate GitHub Sponsors once published.

## License

MIT — see [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
