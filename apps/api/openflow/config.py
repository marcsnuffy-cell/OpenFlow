"""Application settings and security defaults for OpenFlow."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Environment-driven settings with privacy-first, localhost-only defaults."""

    model_config = SettingsConfigDict(
        env_prefix="OPENFLOW_",
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000, ge=1, le=65535)

    data_dir: Path = Field(default_factory=lambda: REPO_ROOT / "data")
    database_url: str | None = Field(default=None)

    auth_required: bool = Field(default=False)
    admin_password: str | None = Field(default=None)
    vault_key: str | None = Field(default=None)

    allowed_file_dirs: str | None = Field(default=None)
    allow_local_network_http: bool = Field(default=False)

    max_concurrent_executions: int = Field(default=4, ge=1, le=64)
    default_node_timeout_seconds: float = Field(default=30.0, gt=0.1, le=3600.0)
    max_history_records: int = Field(default=5000, ge=50, le=200000)
    max_request_body_bytes: int = Field(default=2 * 1024 * 1024, ge=1024, le=50 * 1024 * 1024)
    rate_limit_per_minute: int = Field(default=300, ge=10, le=10000)

    cors_origins: str = Field(
        default="http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:4173,http://localhost:4173"
    )
    enable_extensions: bool = Field(default=True)
    extensions_dir: Path = Field(default_factory=lambda: REPO_ROOT / "extensions")
    templates_dir: Path = Field(default_factory=lambda: REPO_ROOT / "templates")

    @property
    def resolved_data_dir(self) -> Path:
        path = self.data_dir if self.data_dir.is_absolute() else (REPO_ROOT / self.data_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path.resolve()

    @property
    def effective_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        db_path = (self.resolved_data_dir / "openflow.db").as_posix()
        return f"sqlite+aiosqlite:///{db_path}"

    @property
    def sync_database_url(self) -> str:
        return self.effective_database_url.replace("+aiosqlite", "")

    @property
    def is_localhost_binding(self) -> bool:
        return self.host in {"127.0.0.1", "localhost", "::1"}

    @property
    def effective_auth_required(self) -> bool:
        return self.auth_required or not self.is_localhost_binding

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_allowed_file_dirs(self) -> list[Path]:
        if self.allowed_file_dirs:
            dirs = []
            for raw in self.allowed_file_dirs.split(","):
                item = raw.strip()
                if not item:
                    continue
                p = Path(item)
                if not p.is_absolute():
                    p = REPO_ROOT / p
                p.mkdir(parents=True, exist_ok=True)
                dirs.append(p.resolve())
            if dirs:
                return dirs
        sandbox = self.resolved_data_dir / "sandbox"
        sandbox.mkdir(parents=True, exist_ok=True)
        return [sandbox.resolve()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
