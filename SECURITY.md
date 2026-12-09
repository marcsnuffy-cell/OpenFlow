# Security Policy

Security is a core architectural requirement of OpenFlow.

## Security Model Summary

- **Localhost-only by default:** OpenFlow binds to `127.0.0.1:8000` unless explicitly configured otherwise. Binding to a non-loopback address automatically enforces authentication.
- **Encrypted credentials:** Secrets stored in the Credentials Vault are encrypted at rest using Fernet (AES-128-CBC + HMAC-SHA256). Master keys use the OS keyring when available or a restricted-permission keyfile in the data directory.
- **Secret redaction:** Decrypted credential values are tracked during execution and scrubbed from persisted execution logs, API responses, and workflow JSON exports.
- **No `eval()`:** Expression evaluation uses a strict Python AST allowlist. Arbitrary Python code execution is disabled.
- **SSRF protection:** Outbound HTTP requests block private, loopback, link-local, and metadata IP addresses unless `OPENFLOW_ALLOW_LOCAL_NETWORK_HTTP=true` is explicitly configured.
- **File access sandboxing:** Local file nodes resolve canonical paths and only permit access inside `OPENFLOW_ALLOWED_FILE_DIRS`.
- **Extension trust boundary:** Local Python extensions execute in-process and are **not** OS-sandboxed. Only install extensions you trust, inspect their declared permissions, or set `OPENFLOW_ENABLE_EXTENSIONS=false`.

## Supported Versions

| Version | Supported |
| ------- | --------- |
| 0.1.x   | Yes       |

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.

Instead, report security issues privately via GitHub Security Advisories (once the repository is published) or by contacting the maintainer directly. Include:

1. A clear description of the vulnerability and its impact.
2. Steps to reproduce or a minimal proof of concept.
3. Suggested remediation if known.

We aim to acknowledge reports within 72 hours and coordinate disclosure once a fix is ready.
