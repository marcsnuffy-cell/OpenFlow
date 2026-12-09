"""Local file automation nodes (strictly sandboxed via resolve_safe_path)."""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from openflow.nodes.base import BaseNode, NodeContext, NodeField, NodeResult, NodeSpec
from openflow.security import resolve_safe_path


class ReadFileNode(BaseNode):
    spec = NodeSpec(
        type="file.read",
        name="Read File",
        category="file",
        description="Reads UTF-8 text from a file inside the allowed local sandbox directories.",
        icon="FileText",
        color="#FBBF24",
        permissions=["filesystem"],
        fields=[
            NodeField(name="path", label="File Path (sandboxed)", type="string", required=True, placeholder="input.txt"),
            NodeField(name="max_bytes", label="Max Read Bytes", type="number", default=1048576),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        safe_path = resolve_safe_path(str(ctx.config.get("path", "")))
        if not safe_path.is_file():
            raise FileNotFoundError(f"File not found: '{safe_path.name}'.")
        max_bytes = min(max(int(ctx.config.get("max_bytes", 1048576)), 1), 10 * 1024 * 1024)
        raw = safe_path.read_bytes()[:max_bytes]
        text = raw.decode("utf-8", errors="replace")
        ctx.log(f"Read {len(raw)} bytes from '{safe_path.name}'.")
        return NodeResult(output={"content": text, "size_bytes": len(raw), "path": str(safe_path)})


class WriteFileNode(BaseNode):
    spec = NodeSpec(
        type="file.write",
        name="Write File",
        category="file",
        description="Writes or appends UTF-8 text to a file inside the allowed local sandbox directories.",
        icon="FilePen",
        color="#FBBF24",
        permissions=["filesystem"],
        fields=[
            NodeField(name="path", label="File Path (sandboxed)", type="string", required=True, placeholder="output/report.txt"),
            NodeField(name="content", label="Content", type="text", required=True),
            NodeField(name="mode", label="Write Mode", type="select", default="overwrite", options=["overwrite", "append"]),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        safe_path = resolve_safe_path(str(ctx.config.get("path", "")))
        safe_path.parent.mkdir(parents=True, exist_ok=True)
        content = str(ctx.config.get("content", ""))
        mode = str(ctx.config.get("mode", "overwrite"))
        if mode == "append":
            with safe_path.open("a", encoding="utf-8") as fh:
                fh.write(content)
        else:
            safe_path.write_text(content, encoding="utf-8")
        ctx.log(f"Wrote {len(content)} chars to '{safe_path.name}' ({mode}).")
        return NodeResult(output={"path": str(safe_path), "bytes_written": len(content.encode("utf-8"))})


class FileManageNode(BaseNode):
    spec = NodeSpec(
        type="file.manage",
        name="Copy / Move / Rename File",
        category="file",
        description="Copies, moves, or renames files within allowed sandbox directories.",
        icon="FolderSync",
        color="#FBBF24",
        permissions=["filesystem"],
        fields=[
            NodeField(name="operation", label="Operation", type="select", default="copy", options=["copy", "move", "rename"]),
            NodeField(name="source_path", label="Source Path (sandboxed)", type="string", required=True),
            NodeField(name="dest_path", label="Destination Path (sandboxed)", type="string", required=True),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        op = str(ctx.config.get("operation", "copy"))
        src = resolve_safe_path(str(ctx.config.get("source_path", "")))
        dst = resolve_safe_path(str(ctx.config.get("dest_path", "")))
        if not src.exists():
            raise FileNotFoundError(f"Source path not found: '{src.name}'.")
        dst.parent.mkdir(parents=True, exist_ok=True)

        if op == "copy":
            if src.is_dir():
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(src, dst)
        elif op in {"move", "rename"}:
            shutil.move(str(src), str(dst))
        else:
            raise ValueError(f"Unsupported file operation '{op}'.")

        ctx.log(f"Performed '{op}' from '{src.name}' to '{dst.name}'.")
        return NodeResult(output={"operation": op, "source": str(src), "destination": str(dst)})


class OrganizeFilesNode(BaseNode):
    spec = NodeSpec(
        type="file.organize",
        name="List & Organize Files",
        category="file",
        description="Lists files in a sandboxed directory and optionally organizes them into subfolders by extension.",
        icon="FolderKanban",
        color="#FBBF24",
        permissions=["filesystem"],
        fields=[
            NodeField(name="directory", label="Directory (sandboxed)", type="string", required=True, default="."),
            NodeField(name="mode", label="Mode", type="select", default="list", options=["list", "organize_by_extension"]),
            NodeField(name="dry_run", label="Dry Run (preview without moving)", type="boolean", default=True),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        directory = resolve_safe_path(str(ctx.config.get("directory", ".")))
        directory.mkdir(parents=True, exist_ok=True)
        mode = str(ctx.config.get("mode", "list"))
        dry_run = bool(ctx.config.get("dry_run", True))

        files = [p for p in sorted(directory.iterdir()) if p.is_file()]
        actions: list[dict[str, str]] = []
        for f in files:
            ext = f.suffix.lstrip(".").lower() or "no_ext"
            target = resolve_safe_path(str(directory / ext / f.name))
            actions.append({"file": f.name, "extension": ext, "target": str(target)})
            if mode == "organize_by_extension" and not dry_run:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(f), str(target))

        ctx.log(f"Scanned {len(files)} files in '{directory.name}' (mode={mode}, dry_run={dry_run}).")
        return NodeResult(
            output={
                "directory": str(directory),
                "count": len(files),
                "files": [f.name for f in files],
                "actions": actions,
                "dry_run": dry_run,
            }
        )


class ZipArchiveNode(BaseNode):
    spec = NodeSpec(
        type="file.zip",
        name="Compress / Extract ZIP",
        category="file",
        description="Creates a ZIP backup archive of a sandboxed folder or safely extracts a ZIP archive (Zip-Slip protected).",
        icon="Archive",
        color="#FBBF24",
        permissions=["filesystem"],
        fields=[
            NodeField(name="operation", label="Operation", type="select", default="compress", options=["compress", "extract"]),
            NodeField(name="source_path", label="Source File/Folder (sandboxed)", type="string", required=True),
            NodeField(name="dest_path", label="Destination ZIP/Folder (sandboxed)", type="string", required=True),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        op = str(ctx.config.get("operation", "compress"))
        src = resolve_safe_path(str(ctx.config.get("source_path", "")))
        dst = resolve_safe_path(str(ctx.config.get("dest_path", "")))

        if op == "compress":
            if not src.exists():
                raise FileNotFoundError(f"Source path not found: '{src.name}'.")
            dst.parent.mkdir(parents=True, exist_ok=True)
            archived: list[str] = []
            with zipfile.ZipFile(dst, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                if src.is_file():
                    zf.write(src, arcname=src.name)
                    archived.append(src.name)
                else:
                    for item in sorted(src.rglob("*")):
                        if item.is_file():
                            rel = item.relative_to(src).as_posix()
                            zf.write(item, arcname=rel)
                            archived.append(rel)
            ctx.log(f"Compressed {len(archived)} files into '{dst.name}'.")
            return NodeResult(output={"archive": str(dst), "files_count": len(archived), "files": archived})

        if op == "extract":
            if not src.is_file():
                raise FileNotFoundError(f"ZIP archive not found: '{src.name}'.")
            dst.mkdir(parents=True, exist_ok=True)
            extracted: list[str] = []
            with zipfile.ZipFile(src, "r") as zf:
                for member in zf.infolist():
                    # Zip-Slip protection
                    member_target = (dst / Path(member.filename)).resolve()
                    member_target.relative_to(dst.resolve())
                    if member.is_dir():
                        member_target.mkdir(parents=True, exist_ok=True)
                    else:
                        member_target.parent.mkdir(parents=True, exist_ok=True)
                        with zf.open(member, "r") as in_f, member_target.open("wb") as out_f:
                            shutil.copyfileobj(in_f, out_f)
                        extracted.append(member.filename)
            ctx.log(f"Extracted {len(extracted)} files to '{dst.name}'.")
            return NodeResult(output={"destination": str(dst), "files_count": len(extracted), "files": extracted})

        raise ValueError(f"Unsupported archive operation '{op}'.")


FILE_NODES: list[BaseNode] = [
    ReadFileNode(),
    WriteFileNode(),
    FileManageNode(),
    OrganizeFilesNode(),
    ZipArchiveNode(),
]
