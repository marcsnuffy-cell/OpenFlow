"""End-to-end REST API, webhook auth, template import, secret hiding, and WAL mode tests."""

from __future__ import annotations

from httpx import AsyncClient


async def test_health_and_wal_mode(api_client: AsyncClient) -> None:
    resp = await api_client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["sqlite_journal_mode"] == "wal"
    assert data["rss_memory_mb"] > 0


async def test_workflow_crud_export_import_execute_retry(api_client: AsyncClient) -> None:
    payload = {
        "name": "Greeting Flow",
        "description": "Formats a welcome message",
        "tags": ["demo", "starter"],
        "definition": {
            "nodes": [
                {"id": "t1", "type": "trigger.manual", "label": "Start", "config": {"default_payload": {"who": "world"}}},
                {
                    "id": "f1",
                    "type": "data.text_format",
                    "label": "Shout",
                    "config": {"template": "hello {{ $input.who }}", "operation": "upper"},
                },
            ],
            "edges": [{"id": "e1", "source": "t1", "target": "f1"}],
        },
    }
    create_resp = await api_client.post("/api/workflows", json=payload)
    assert create_resp.status_code == 201
    wf_id = create_resp.json()["id"]

    # Execute
    exec_resp = await api_client.post(f"/api/workflows/{wf_id}/execute", json={"payload": {"who": "openflow"}})
    assert exec_resp.status_code == 200
    exec_data = exec_resp.json()
    assert exec_data["status"] == "succeeded"
    assert exec_data["steps"][-1]["output_data"]["text"] == "HELLO OPENFLOW"

    # Retry execution
    retry_resp = await api_client.post(f"/api/executions/{exec_data['id']}/retry")
    assert retry_resp.status_code == 200
    assert retry_resp.json()["retried_from_id"] == exec_data["id"]

    # Export & re-import
    exp_resp = await api_client.get(f"/api/workflows/{wf_id}/export")
    assert exp_resp.status_code == 200
    exported = exp_resp.json()
    assert exported["schema_version"] == 1

    exported["name"] = "Imported Greeting Flow"
    imp_resp = await api_client.post("/api/workflows/import", json=exported)
    assert imp_resp.status_code == 201
    assert imp_resp.json()["name"] == "Imported Greeting Flow"

    # Bulk archive
    bulk_resp = await api_client.post("/api/workflows/bulk", json={"ids": [wf_id], "action": "archive"})
    assert bulk_resp.status_code == 200
    assert bulk_resp.json()["affected"] == 1


async def test_credentials_never_expose_plaintext_and_webhook_auth(api_client: AsyncClient) -> None:
    cred_resp = await api_client.post(
        "/api/credentials",
        json={
            "name": "hook_secret",
            "provider": "webhook",
            "description": "Bearer token for test webhook",
            "secrets": {"token": "my-ultra-secret-bearer"},
        },
    )
    assert cred_resp.status_code == 201
    assert "my-ultra-secret-bearer" not in cred_resp.text
    assert cred_resp.json()["field_keys"] == ["token"]

    list_resp = await api_client.get("/api/credentials")
    assert list_resp.status_code == 200
    assert "my-ultra-secret-bearer" not in list_resp.text

    # Create active authenticated webhook workflow
    wf_resp = await api_client.post(
        "/api/workflows",
        json={
            "name": "Authenticated Hook",
            "is_active": True,
            "definition": {
                "nodes": [
                    {
                        "id": "wh",
                        "type": "trigger.webhook",
                        "config": {
                            "path": "secure-ping",
                            "auth_mode": "bearer",
                            "credential_name": "hook_secret",
                        },
                    },
                    {
                        "id": "resp",
                        "type": "network.webhook_response",
                        "config": {"status_code": 201, "body": {"echo": "{{ $input.body.msg }}"}},
                    },
                ],
                "edges": [{"id": "e1", "source": "wh", "target": "resp"}],
            },
        },
    )
    assert wf_resp.status_code == 201

    # Unauthorized request blocked
    bad_hook = await api_client.post("/api/webhooks/secure-ping", json={"msg": "hi"})
    assert bad_hook.status_code == 401

    # Authorized request succeeds with custom WebhookResponse
    ok_hook = await api_client.post(
        "/api/webhooks/secure-ping",
        headers={"Authorization": "Bearer my-ultra-secret-bearer"},
        json={"msg": "hello-webhook"},
    )
    assert ok_hook.status_code == 201
    assert ok_hook.json() == {"echo": "hello-webhook"}


async def test_all_shipped_templates_validate_and_import(api_client: AsyncClient) -> None:
    tpl_resp = await api_client.get("/api/templates")
    assert tpl_resp.status_code == 200
    templates = tpl_resp.json()["items"]
    assert len(templates) >= 7

    # Import CSV-to-JSON template and execute it end-to-end
    imp = await api_client.post("/api/templates/csv-to-json-pipeline/import")
    assert imp.status_code == 201
    wf_id = imp.json()["id"]

    run = await api_client.post(f"/api/workflows/{wf_id}/execute", json={})
    assert run.status_code == 200
    assert run.json()["status"] == "succeeded"


async def test_extensions_and_system_overview(api_client: AsyncClient) -> None:
    ext_resp = await api_client.get("/api/extensions")
    assert ext_resp.status_code == 200
    exts = ext_resp.json()["items"]
    assert any(e["id"] == "example-text-stats" and e["status"] == "loaded" for e in exts)

    ov_resp = await api_client.get("/api/system/overview")
    assert ov_resp.status_code == 200
    assert ov_resp.json()["nodes_count"] >= 30
