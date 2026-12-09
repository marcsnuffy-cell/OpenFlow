"""Encrypted credential vault with optional OS keyring storage and log redaction."""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from openflow.config import Settings, get_settings

KEYRING_SERVICE = "openflow-credential-vault"
KEYRING_USERNAME = "master-key"
REDACTED = "***REDACTED***"


class VaultError(RuntimeError):
    """Raised when credential encryption or decryption fails."""


class CredentialVault:
    """Manages authenticated encryption (Fernet) of credentials and secret redaction."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._fernet: Fernet | None = None
        self._key_source: str = "uninitialized"

    @property
    def key_source(self) -> str:
        if self._fernet is None:
            self._load_or_create_fernet()
        return self._key_source

    def _key_file_path(self) -> Path:
        return self._settings.resolved_data_dir / ".vault.key"

    def _try_keyring_get(self) -> str | None:
        try:
            import keyring

            return keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
        except Exception:
            return None

    def _try_keyring_set(self, key: str) -> bool:
        try:
            import keyring

            keyring.set_password(KEYRING_SERVICE, KEYRING_USERNAME, key)
            return True
        except Exception:
            return False

    def _load_or_create_fernet(self) -> Fernet:
        if self._fernet is not None:
            return self._fernet

        # 1. Explicit environment variable (deterministic for CI/tests/self-hosted)
        if self._settings.vault_key:
            key = self._settings.vault_key.strip().encode("utf-8")
            self._fernet = Fernet(key)
            self._key_source = "env"
            return self._fernet

        # 2. Local keyfile inside data_dir (checked before keyring when isolated data_dir is used)
        key_file = self._key_file_path()
        if key_file.exists():
            raw = key_file.read_text(encoding="utf-8").strip().encode("utf-8")
            self._fernet = Fernet(raw)
            self._key_source = "keyfile"
            return self._fernet

        # 3. Try OS keyring if using default data directory
        kr_val = self._try_keyring_get()
        if kr_val:
            try:
                self._fernet = Fernet(kr_val.strip().encode("utf-8"))
                self._key_source = "os_keyring"
                return self._fernet
            except Exception:
                pass

        # 4. Generate a fresh 256-bit Fernet key
        new_key = Fernet.generate_key().decode("utf-8")
        if self._try_keyring_set(new_key):
            self._key_source = "os_keyring"
        else:
            key_file.parent.mkdir(parents=True, exist_ok=True)
            key_file.write_text(new_key, encoding="utf-8")
            try:
                os.chmod(key_file, stat.S_IRUSR | stat.S_IWUSR)
            except OSError:
                pass
            self._key_source = "keyfile"

        self._fernet = Fernet(new_key.encode("utf-8"))
        return self._fernet

    def encrypt_secrets(self, secrets_dict: dict[str, str]) -> str:
        try:
            fernet = self._load_or_create_fernet()
            payload = json.dumps(secrets_dict, separators=(",", ":")).encode("utf-8")
            return fernet.encrypt(payload).decode("utf-8")
        except Exception as exc:
            raise VaultError(f"Failed to encrypt credential payload: {exc}") from exc

    def decrypt_secrets(self, encrypted_payload: str) -> dict[str, str]:
        try:
            fernet = self._load_or_create_fernet()
            raw = fernet.decrypt(encrypted_payload.encode("utf-8"))
            parsed = json.loads(raw.decode("utf-8"))
            if not isinstance(parsed, dict):
                raise VaultError("Corrupted credential payload.")
            return {str(k): str(v) for k, v in parsed.items()}
        except InvalidToken as exc:
            raise VaultError("Unable to decrypt credential: invalid key or corrupted ciphertext.") from exc
        except Exception as exc:
            raise VaultError(f"Failed to decrypt credential payload: {exc}") from exc


def redact_value(value: Any, secrets_to_mask: set[str]) -> Any:
    """Recursively scrub known secret values from strings, dicts, and lists."""
    active_secrets = [s for s in secrets_to_mask if s and len(s) >= 3]
    if not active_secrets:
        return value

    if isinstance(value, str):
        masked = value
        for secret in active_secrets:
            if secret in masked:
                masked = masked.replace(secret, REDACTED)
        return masked
    if isinstance(value, dict):
        return {k: redact_value(v, secrets_to_mask) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_value(item, secrets_to_mask) for item in value]
    return value


_default_vault: CredentialVault | None = None


def get_vault() -> CredentialVault:
    global _default_vault
    if _default_vault is None:
        _default_vault = CredentialVault()
    return _default_vault


def reset_vault() -> None:
    global _default_vault
    _default_vault = None
