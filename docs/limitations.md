# Known Limitations

We document current architectural boundaries transparently so you can evaluate OpenFlow accurately:

1. **Working Title:** "OpenFlow" overlaps with existing software/networking projects. A distinctive public name should be selected prior to a `v1.0.0` public launch.
2. **External Side-Effect Delivery Semantics:** OpenFlow executes workflow steps cleanly and recovers from crashes by marking interrupted runs, but it **does not** claim exactly-once execution for arbitrary external HTTP/SMTP/webhook services.
3. **Single-Process Scheduler:** APScheduler runs inside the API process. If deploying behind Uvicorn/Gunicorn with scheduled workflows active, run with `--workers 1` to avoid duplicate cron triggers.
4. **OAuth2 Integrations:** Interactive OAuth2 flows (Gmail, Google Sheets, Google Calendar) are planned for Phase 4 and are intentionally not displayed as available in `v0.1.0`.
5. **Local Extension Isolation:** Local extensions in `./extensions` run inside the Python backend process without OS container sandboxing. Only install extensions you have audited.
6. **File System Watcher & HTTP Polling Triggers:** Planned for Phase 4; `v0.1.0` supports Manual, Cron, Interval, and Webhook triggers.
