# Changelog

All notable changes to OpenFlow will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-09

### Added
- Initial monorepo structure (`apps/api`, `apps/web`, `packages/extension-sdk`, `extensions`, `templates`, `docs`, `benchmarks`, `scripts`).
- FastAPI backend with SQLAlchemy async, SQLite WAL mode, and Alembic migrations.
- Independent async DAG workflow execution engine with parallel branches, conditional routing, loops, retries with exponential backoff, timeouts, cancellation, concurrency limits, and crash recovery.
- APScheduler integration for cron and interval schedules, plus authenticated webhook trigger endpoints.
- Encrypted Credential Vault (Fernet + optional OS keyring) with log and export redaction.
- Global and workflow variables with AST-safe expression interpolation.
- Built-in trigger, logic, data, network, productivity, local file automation, and optional AI nodes.
- Visual Workflow Studio built with React, TypeScript, Vite, Tailwind CSS, React Flow, and Zustand.
- Full multi-page UI (Overview, Workflows, Studio, Executions, Integrations, Templates, Credentials, Variables, Extensions, Settings, Documentation) with command palette and dark/light/system themes.
- Verified importable workflow templates and Python Extension SDK with an example extension.
- Unit, integration, security, validation, scheduler, and recovery tests plus memory/execution benchmarks.
