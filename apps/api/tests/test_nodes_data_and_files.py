"""Tests for data processing, local sandboxed file automation, SQLite query, and extension nodes."""

from __future__ import annotations

from pathlib import Path

from openflow.database import get_session_factory
from openflow.engine import get_workflow_engine
from openflow.models import Workflow
from openflow.nodes.registry import get_registry


async def test_csv_dedup_write_zip_extract_and_extension(test_env: Path) -> None:
    sandbox = test_env / "data" / "sandbox"
    (sandbox / "docs").mkdir(parents=True, exist_ok=True)
    (sandbox / "docs" / "hello.txt").write_text("OpenFlow runs locally with low memory.", encoding="utf-8")

    # Verify example extension loaded
    registry = get_registry()
    assert registry.get("ext.text_stats") is not None

    definition = {
        "nodes": [
            {"id": "t", "type": "trigger.manual", "config": {}},
            {"id": "read", "type": "file.read", "config": {"path": "docs/hello.txt"}},
            {"id": "stats", "type": "ext.text_stats", "config": {"text": "{{ $input.content }}"}},
            {
                "id": "zip",
                "type": "file.zip",
                "config": {"operation": "compress", "source_path": "docs", "dest_path": "out/docs.zip"},
            },
            {
                "id": "unzip",
                "type": "file.zip",
                "config": {"operation": "extract", "source_path": "out/docs.zip", "dest_path": "restored"},
            },
            {
                "id": "sqlite_create",
                "type": "data.sqlite_query",
                "config": {
                    "db_path": "metrics.db",
                    "query": "CREATE TABLE IF NOT EXISTS stats (words INTEGER)",
                },
            },
            {
                "id": "sqlite_insert",
                "type": "data.sqlite_query",
                "config": {
                    "db_path": "metrics.db",
                    "query": "INSERT INTO stats (words) VALUES (?)",
                    "params": ["{{ $nodes.stats.words }}"],
                },
            },
        ],
        "edges": [
            {"id": "e1", "source": "t", "target": "read"},
            {"id": "e2", "source": "read", "target": "stats"},
            {"id": "e3", "source": "stats", "target": "zip"},
            {"id": "e4", "source": "zip", "target": "unzip"},
            {"id": "e5", "source": "unzip", "target": "sqlite_create"},
            {"id": "e6", "source": "sqlite_create", "target": "sqlite_insert"},
        ],
    }

    async with get_session_factory()() as session:
        wf = Workflow(name="Files + SQLite + Extension", definition=definition)
        session.add(wf)
        await session.commit()
        await session.refresh(wf)
        wf_id = wf.id

    execution, _ = await get_workflow_engine().execute_workflow(wf_id)
    assert execution.status == "succeeded"
    assert (sandbox / "restored" / "hello.txt").read_text(encoding="utf-8").startswith("OpenFlow")
    assert (sandbox / "metrics.db").exists()
