"""Node & Extension Registry."""

from __future__ import annotations

import importlib.util
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

from openflow.config import get_settings
from openflow.nodes.ai import AI_NODES
from openflow.nodes.base import BaseNode, NodeSpec
from openflow.nodes.data import DATA_NODES
from openflow.nodes.files import FILE_NODES
from openflow.nodes.logic import LOGIC_NODES
from openflow.nodes.network import NETWORK_NODES
from openflow.nodes.productivity import PRODUCTIVITY_NODES
from openflow.nodes.triggers import TRIGGER_NODES

ALLOWED_EXTENSION_PERMISSIONS = {"network", "filesystem", "credentials", "none"}


@dataclass
class ExtensionRecord:
    id: str
    name: str
    version: str
    description: str
    author: str
    permissions: list[str]
    node_types: list[str]
    path: str
    status: str = "loaded"
    error: str | None = None
    trust_warning: str = (
        "Local Python extensions execute in-process without OS container sandboxing. "
        "Only enable extensions you trust."
    )
    compatible_api: str = ">=0.1.0"
    manifest: dict = field(default_factory=dict)


class NodeRegistry:
    """Stores all registered built-in nodes and validated local extensions."""

    def __init__(self) -> None:
        self._nodes: dict[str, BaseNode] = {}
        self._extensions: list[ExtensionRecord] = []
        self._load_builtins()

    def _load_builtins(self) -> None:
        for group in (
            TRIGGER_NODES,
            LOGIC_NODES,
            DATA_NODES,
            NETWORK_NODES,
            PRODUCTIVITY_NODES,
            FILE_NODES,
            AI_NODES,
        ):
            for node in group:
                self.register(node)

    def register(self, node: BaseNode) -> None:
        self._nodes[node.spec.type] = node

    def get(self, node_type: str) -> BaseNode | None:
        return self._nodes.get(node_type)

    def get_spec(self, node_type: str) -> NodeSpec | None:
        node = self._nodes.get(node_type)
        return node.spec if node else None

    def list_specs(self) -> list[NodeSpec]:
        return [n.spec for n in self._nodes.values()]

    def list_extensions(self) -> list[ExtensionRecord]:
        return list(self._extensions)

    def load_local_extensions(self, extensions_dir: Path | None = None) -> list[ExtensionRecord]:
        """Discover and validate local extensions containing extension.json + node.py."""
        settings = get_settings()
        if not settings.enable_extensions:
            return []

        target_dir = extensions_dir or settings.extensions_dir
        if not target_dir.exists() or not target_dir.is_dir():
            return []

        # Ensure packages/extension-sdk is importable
        sdk_path = target_dir.parent / "packages" / "extension-sdk"
        if sdk_path.exists() and str(sdk_path) not in sys.path:
            sys.path.insert(0, str(sdk_path))

        loaded: list[ExtensionRecord] = []
        for entry in sorted(target_dir.iterdir()):
            if not entry.is_dir():
                continue
            manifest_path = entry / "extension.json"
            if not manifest_path.exists():
                continue

            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                ext_id = str(manifest["id"])
                name = str(manifest["name"])
                version = str(manifest.get("version", "0.1.0"))
                description = str(manifest.get("description", ""))
                author = str(manifest.get("author", "Unknown"))
                permissions = [str(p) for p in manifest.get("permissions", [])]
                entrypoint = str(manifest.get("entrypoint", "node.py"))

                unknown_perms = set(permissions) - ALLOWED_EXTENSION_PERMISSIONS
                if unknown_perms:
                    raise ValueError(f"Unsupported permission declarations: {sorted(unknown_perms)}")

                module_file = (entry / entrypoint).resolve()
                module_file.relative_to(entry.resolve())
                if not module_file.is_file():
                    raise FileNotFoundError(f"Entrypoint '{entrypoint}' not found.")

                mod_name = f"openflow_ext_{ext_id.replace('-', '_')}"
                spec = importlib.util.spec_from_file_location(mod_name, module_file)
                if spec is None or spec.loader is None:
                    raise RuntimeError("Could not load Python extension module spec.")
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)

                register_fn = getattr(module, "register_nodes", None)
                if not callable(register_fn):
                    raise ValueError("Extension entrypoint must export a register_nodes() function.")

                nodes = register_fn()
                if not isinstance(nodes, list) or not all(isinstance(n, BaseNode) for n in nodes):
                    raise ValueError("register_nodes() must return a list of BaseNode instances.")

                node_types: list[str] = []
                for n in nodes:
                    n.spec.source = f"extension:{ext_id}"
                    n.spec.permissions = permissions
                    self.register(n)
                    node_types.append(n.spec.type)

                record = ExtensionRecord(
                    id=ext_id,
                    name=name,
                    version=version,
                    description=description,
                    author=author,
                    permissions=permissions,
                    node_types=node_types,
                    path=str(entry),
                    status="loaded",
                    compatible_api=str(manifest.get("compatible_api", ">=0.1.0")),
                    manifest=manifest,
                )
            except Exception as exc:
                record = ExtensionRecord(
                    id=entry.name,
                    name=entry.name,
                    version="0.0.0",
                    description="Extension failed validation.",
                    author="Unknown",
                    permissions=[],
                    node_types=[],
                    path=str(entry),
                    status="invalid",
                    error=str(exc),
                )

            loaded.append(record)

        self._extensions = loaded
        return loaded


_registry: NodeRegistry | None = None


def get_registry() -> NodeRegistry:
    global _registry
    if _registry is None:
        _registry = NodeRegistry()
        _registry.load_local_extensions()
    return _registry


def reset_registry() -> None:
    global _registry
    _registry = None
