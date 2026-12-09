# Installation Guide

OpenFlow is designed to install in under 5 minutes without Docker, Redis, or cloud accounts.

## Requirements

- **Python:** 3.11 or newer (`uv` recommended, or standard `python -m venv` + `pip`)
- **Node.js:** 20 LTS or 22 LTS with npm
- **Hardware:** Runs comfortably on consumer laptops (tested on Intel Core i5 / integrated graphics / 8–16 GB RAM)

## Windows 11

```powershell
# 1. Clone the repository and open a PowerShell terminal in the project root
.\scripts\dev.ps1
```

Or start backend and frontend manually in two terminals:

```powershell
# Terminal 1 — Backend API
cd apps\api
uv sync
uv run alembic upgrade head
uv run uvicorn openflow.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — Frontend Studio
cd apps\web
npm install
npm run dev
```

## Linux & macOS

```bash
chmod +x scripts/dev.sh
./scripts/dev.sh
```

## Optional Docker Deployment

Docker is **not** required for local usage, but an optional `Dockerfile` and `docker-compose.yml` are provided for headless self-hosted servers:

```bash
export OPENFLOW_ADMIN_PASSWORD="choose-a-strong-password"
docker compose up --build -d
```

When binding to non-localhost interfaces (`0.0.0.0`), OpenFlow automatically enforces bearer-token authentication.
