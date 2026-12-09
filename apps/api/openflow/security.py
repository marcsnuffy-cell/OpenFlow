"""Security controls: password hashing, SSRF guard, path sandbox, rate limiting, and request size checks."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import secrets
import socket
import time
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import urlparse

from openflow.config import Settings, get_settings


class SecurityError(ValueError):
    """Raised when a security policy blocks an unsafe operation."""


def hash_password(password: str, salt: bytes | None = None) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256 (600k iterations)."""
    raw_salt = salt or secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), raw_salt, 600_000)
    return f"pbkdf2_sha256$600000${raw_salt.hex()}${dk.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    """Verify a password against a stored PBKDF2-HMAC-SHA256 digest."""
    try:
        scheme, iterations_str, salt_hex, dk_hex = encoded.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iterations_str)
        raw_salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), raw_salt, iterations)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def verify_hmac_signature(payload: bytes, secret: str, signature_header: str) -> bool:
    """Verify SHA-256 HMAC signature (supports optional 'sha256=' prefix)."""
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    provided = signature_header.strip()
    if provided.startswith("sha256="):
        provided = provided[len("sha256=") :]
    return hmac.compare_digest(expected, provided)


def _is_disallowed_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_outbound_url(url: str, *, allow_local_network: bool | None = None) -> str:
    """Validate an outbound HTTP/HTTPS URL against SSRF rules."""
    settings = get_settings()
    allow_local = (
        settings.allow_local_network_http if allow_local_network is None else allow_local_network
    )

    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise SecurityError(f"Unsupported URL scheme '{parsed.scheme}'. Only http and https are allowed.")
    if not parsed.hostname:
        raise SecurityError("URL must include a valid hostname.")

    hostname = parsed.hostname.lower()
    if allow_local:
        return url.strip()

    if hostname in {"localhost", "localhost.localdomain", "metadata.google.internal"} or hostname.endswith(".local"):
        raise SecurityError(f"Blocked SSRF target hostname: '{hostname}'.")

    # Direct IP literal check
    try:
        ip_obj = ipaddress.ip_address(hostname)
        if _is_disallowed_ip(ip_obj):
            raise SecurityError(f"Blocked private/loopback IP address: {ip_obj}.")
        return url.strip()
    except ValueError:
        pass

    # DNS resolution check (if resolvable)
    try:
        infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
        for info in infos:
            addr = info[4][0]
            ip_obj = ipaddress.ip_address(addr)
            if _is_disallowed_ip(ip_obj):
                raise SecurityError(
                    f"Blocked SSRF target '{hostname}' resolving to private/local IP {ip_obj}."
                )
    except socket.gaierror:
        # Let HTTP client report DNS failure cleanly if offline or unreachable
        pass

    return url.strip()


def resolve_safe_path(user_path: str, settings: Settings | None = None) -> Path:
    """Resolve a user-provided path and ensure it stays within allowed sandbox directories."""
    if not user_path or "\x00" in user_path:
        raise SecurityError("Invalid file path.")

    cfg = settings or get_settings()
    allowed_dirs = cfg.resolved_allowed_file_dirs
    raw = Path(user_path)

    candidate = raw.resolve() if raw.is_absolute() else (allowed_dirs[0] / raw).resolve()

    for base in allowed_dirs:
        base_resolved = base.resolve()
        try:
            candidate.relative_to(base_resolved)
            return candidate
        except ValueError:
            continue

    allowed_str = ", ".join(str(d) for d in allowed_dirs)
    raise SecurityError(
        f"Path traversal blocked: '{user_path}' resolves outside allowed directories ({allowed_str})."
    )


class InMemoryRateLimiter:
    """Sliding-window in-memory rate limiter keyed by client IP."""

    def __init__(self, max_requests: int = 300, window_seconds: float = 60.0) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> bool:
        now = time.monotonic()
        bucket = self._buckets[key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True
