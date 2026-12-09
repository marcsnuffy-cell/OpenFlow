"""Reproducible benchmark measuring OpenFlow idle RSS memory, 100-node validation, and DAG execution latency."""

from __future__ import annotations

import asyncio
import os
import platform
import tempfile
import time
from pathlib import Path

import psutil
from cryptography.fernet import Fernet


async def run_benchmarks() -> None:
    with tempfile.TemporaryDirectory(prefix="openflow-bench-") as tmp:
        tmp_path = Path(tmp)
        db_file = tmp_path / "bench.db"
        sandbox = tmp_path / "sandbox"
        sandbox.mkdir(parents=True, exist_ok=True)

        os.environ["OPENFLOW_DATA_DIR"] = str(tmp_path)
        os.environ["OPENFLOW_DATABASE_URL"] = f"sqlite+aiosqlite:///{db_file.as_posix()}"
        os.environ["OPENFLOW_ALLOWED_FILE_DIRS"] = str(sandbox)
        os.environ["OPENFLOW_VAULT_KEY"] = Fernet.generate_key().decode("utf-8")

        t_import0 = time.perf_counter()
        from openflow.database import create_all_tables, dispose_db_engine, get_session_factory, init_db_engine
        from openflow.engine import get_workflow_engine
        from openflow.main import create_app
        from openflow.models import Workflow
        from openflow.validator import validate_workflow_definition

        app = create_app()
        t_boot_ms = (time.perf_counter() - t_import0) * 1000.0

        init_db_engine()
        await create_all_tables()
        proc = psutil.Process(os.getpid())
        idle_rss_mb = proc.memory_info().rss / (1024 * 1024)

        # Build a 100-node DAG workflow
        nodes = [{"id": "n0", "type": "trigger.manual", "label": "Start", "config": {"default_payload": {"v": 1}}}]
        edges = []
        for i in range(1, 100):
            nodes.append(
                {
                    "id": f"n{i}",
                    "type": "logic.transform",
                    "label": f"Step {i}",
                    "position": {"x": i * 180, "y": 100},
                    "config": {"mapping": {"step": i, "prev": f"{{{{ $nodes.n{i-1} }}}}"}},
                }
            )
            edges.append({"id": f"e{i}", "source": f"n{i-1}", "target": f"n{i}"})
        definition = {"nodes": nodes, "edges": edges, "groups": []}

        t_val0 = time.perf_counter()
        val_res = validate_workflow_definition(definition)
        val_ms = (time.perf_counter() - t_val0) * 1000.0
        assert val_res.valid

        # Execute a 20-node workflow 5 times
        small_def = {"nodes": nodes[:20], "edges": edges[:19], "groups": []}
        async with get_session_factory()() as session:
            wf = Workflow(name="Bench 20-Node DAG", definition=small_def)
            session.add(wf)
            await session.commit()
            await session.refresh(wf)
            wf_id = wf.id

        engine = get_workflow_engine()
        run_times = []
        for _ in range(5):
            t0 = time.perf_counter()
            ex, _ = await engine.execute_workflow(wf_id)
            assert ex.status == "succeeded"
            run_times.append((time.perf_counter() - t0) * 1000.0)

        post_rss_mb = proc.memory_info().rss / (1024 * 1024)
        await dispose_db_engine()

        print("=== OpenFlow Benchmark Results ===")
        print(f"Environment: Python {platform.python_version()} on {platform.system()} {platform.release()} ({platform.machine()})")
        print(f"App import & create_app(): {t_boot_ms:.1f} ms")
        print(f"Backend idle RSS memory: {idle_rss_mb:.2f} MB (target: < 300 MB)")
        print(f"Post-execution RSS memory: {post_rss_mb:.2f} MB")
        print(f"100-node DAG validation: {val_ms:.2f} ms")
        print(
            f"20-node workflow execution (5 runs): "
            f"avg {sum(run_times)/len(run_times):.1f} ms, min {min(run_times):.1f} ms, max {max(run_times):.1f} ms"
        )
        assert app is not None


if __name__ == "__main__":
    asyncio.run(run_benchmarks())
