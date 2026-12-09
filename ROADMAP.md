# OpenFlow Roadmap

This roadmap tracks concrete engineering milestones. Features are marked complete only when implemented and verified with automated tests.

## Phase 0 — Foundation (Completed)
- [x] Monorepo structure (`apps/api`, `apps/web`, `packages/extension-sdk`, `extensions`, `templates`, `docs`, `benchmarks`, `scripts`)
- [x] Licensing (MIT), governance, security policy, contributing guide, and sponsorship readiness docs
- [x] Architecture & schema versioning specification (`schema_version: 1`)
- [x] GitHub Actions CI workflow (Pytest, Ruff, Vitest, ESLint, TypeScript build)

## Phase 1 — Core MVP (Completed)
- [x] SQLite (WAL mode) persistence with SQLAlchemy async & Alembic migrations
- [x] Workflow definition & DAG validator (cycle detection, orphan checks, config validation)
- [x] Independent async execution engine (sequential, parallel branches, branching/routing, retries, exponential backoff, timeouts, cancellation, concurrency cap, crash recovery)
- [x] APScheduler cron & interval trigger manager
- [x] Encrypted Credential Vault (Fernet + optional OS keyring + redaction)
- [x] Global & workflow variables + AST-safe expression engine
- [x] Visual Workflow Studio (React Flow canvas, drag-and-drop, undo/redo, copy/paste, auto-layout, inline validation, single-node test, live execution overlay, JSON import/export)

## Phase 2 — Usable Beta (Completed)
- [x] Local file automation nodes with path-traversal sandboxing
- [x] Webhook trigger endpoints with optional HMAC/bearer authentication
- [x] Email (SMTP), Discord, Slack, Telegram, GitHub, RSS, CSV, SQLite, and optional Ollama/OpenAI-compatible nodes
- [x] Verified, executable workflow templates
- [x] Full contextual multi-page UI (Overview, Workflows, Studio, Executions, Integrations, Templates, Credentials, Variables, Extensions, Settings, Documentation)
- [x] Search, filtering, sorting, pagination, favorites, tags, archive, bulk actions, command palette, and dark/light/system themes
- [x] Notifications / execution failure alert log
- [x] Local Extension SDK and working example extension

## Phase 3 — Public Release Readiness (In Progress)
- [ ] Final public name selection (resolve "OpenFlow" naming overlap before public launch)
- [ ] Cross-platform installer verification on fresh Windows 11, Ubuntu LTS, and macOS machines
- [ ] Playwright E2E suite in CI and recorded real UI screenshots / onboarding GIFs
- [ ] Independent security review and threat-model audit
- [ ] Versioned `v1.0.0` release packages & optional Docker image verification

## Phase 4 — Expansion (Planned)
- [ ] OAuth2 interactive credential flows for Gmail, Google Sheets, and Google Calendar
- [ ] File system watcher (`watchdog`) and HTTP polling persistent triggers
- [ ] Subprocess / isolated worker execution option for third-party extensions
- [ ] Optional lightweight desktop wrapper (Tauri / PyWebView)
- [ ] Curated community template & extension directory
