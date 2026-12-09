"""Shared pytest fixtures providing isolated SQLite WAL databases and vault keys."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient

from openflow.config import reset_settings_cache
from openflow.database import create_all_tables, dispose_db_engine, init_db_engine
from openflow.main import create_app
from openflow.nodes.registry import reset_registry
from openflow.vault import reset_vault


@pytest.fixture
async def test_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Path]:
    data_dir = tmp_path / "data"
    sandbox_dir = data_dir / "sandbox"
    sandbox_dir.mkdir(parents=True, exist_ok=True)
    db_file = data_dir / "test_openflow.db"

    monkeypatch.setenv("OPENFLOW_DATA_DIR", str(data_dir))
    monkeypatch.setenv("OPENFLOW_DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("OPENFLOW_ALLOWED_FILE_DIRS", str(sandbox_dir))
    monkeypatch.setenv("OPENFLOW_VAULT_KEY", Fernet.generate_key().decode("utf-8"))
    monkeypatch.setenv("OPENFLOW_AUTH_REQUIRED", "false")
    monkeypatch.setenv("OPENFLOW_HOST", "127.0.0.1")

    reset_settings_cache()
    reset_vault()
    reset_registry()
    init_db_engine()
    await create_all_tables()
    try:
        yield tmp_path
    finally:
        await dispose_db_engine()
        reset_vault()
        reset_settings_cache()


@pytest.fixture
async def api_client(test_env: Path) -> AsyncIterator[AsyncClient]:
    app = create_app()
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client:
            yield client
