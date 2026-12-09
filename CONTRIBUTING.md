# Contributing to OpenFlow

Thank you for your interest in contributing to OpenFlow!

## Principles

- Keep OpenFlow lightweight, local-first, and privacy-respecting.
- Never add mandatory cloud accounts, paid APIs, or silent telemetry.
- Any feature surfaced in the UI must actually work end-to-end.
- Follow the security model in [SECURITY.md](SECURITY.md) (no `eval()`, parameterized SQL, path sandboxing, SSRF checks, secret redaction).

## Local Development Setup

### Backend (`apps/api`)
```bash
cd apps/api
uv sync --dev
uv run alembic upgrade head
uv run pytest
uv run ruff check .
```

### Frontend (`apps/web`)
```bash
cd apps/web
npm install
npm run typecheck
npm run lint
npm test
npm run build
```

## Pull Request Guidelines

1. Fork the repository and create a focused branch (`feat/...`, `fix/...`, `docs/...`).
2. Add or update automated tests covering your changes (never weaken existing tests).
3. Ensure backend (`pytest`, `ruff`) and frontend (`typecheck`, `lint`, `vitest`, `build`) pass cleanly.
4. Keep commits clear, atomic, and well-described.
5. Update documentation (`docs/`, `CHANGELOG.md`) when adding nodes, endpoints, or settings.

## Good First Issues

Looking for a place to start? Areas with well-scoped tasks include:
- Adding new data transformation nodes with unit tests.
- Writing verified workflow templates in `templates/`.
- Improving keyboard navigation and accessibility in the Studio.
- Testing installation scripts on different Linux distributions and macOS versions.
