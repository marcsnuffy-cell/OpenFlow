"""Security tests: encrypted vault, redaction, password hashing, SSRF, and path traversal."""

from __future__ import annotations

from pathlib import Path

import pytest

from openflow.security import (
    SecurityError,
    hash_password,
    resolve_safe_path,
    validate_outbound_url,
    verify_hmac_signature,
    verify_password,
)
from openflow.vault import REDACTED, get_vault, redact_value


def test_vault_encrypt_decrypt_and_redaction(test_env: Path) -> None:
    vault = get_vault()
    original = {"api_key": "sk-super-secret-token-999", "host": "smtp.example.com"}
    cipher = vault.encrypt_secrets(original)
    assert "sk-super-secret-token-999" not in cipher
    assert vault.decrypt_secrets(cipher) == original

    masked = redact_value(
        {"log": "Calling API with sk-super-secret-token-999", "nested": ["sk-super-secret-token-999"]},
        {"sk-super-secret-token-999"},
    )
    assert masked["log"] == f"Calling API with {REDACTED}"
    assert masked["nested"] == [REDACTED]


def test_password_hashing_and_hmac() -> None:
    encoded = hash_password("correct-horse-battery")
    assert verify_password("correct-horse-battery", encoded) is True
    assert verify_password("wrong-password", encoded) is False

    import hashlib
    import hmac

    body = b'{"event":"ping"}'
    sig = hmac.new(b"my-secret", body, hashlib.sha256).hexdigest()
    assert verify_hmac_signature(body, "my-secret", f"sha256={sig}") is True
    assert verify_hmac_signature(body, "my-secret", "sha256=deadbeef") is False


@pytest.mark.parametrize(
    "blocked_url",
    [
        "http://127.0.0.1:8000/api/health",
        "http://localhost/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/internal",
        "http://192.168.1.1/router",
        "file:///etc/passwd",
        "ftp://example.com/file",
    ],
)
def test_ssrf_blocks_private_and_non_http_urls(test_env: Path, blocked_url: str) -> None:
    with pytest.raises(SecurityError):
        validate_outbound_url(blocked_url)


def test_path_traversal_blocked(test_env: Path) -> None:
    safe = resolve_safe_path("reports/summary.txt")
    assert safe.name == "summary.txt"

    with pytest.raises(SecurityError):
        resolve_safe_path("../../outside_secret.txt")

    with pytest.raises(SecurityError):
        resolve_safe_path(str(test_env / "escape.txt"))
