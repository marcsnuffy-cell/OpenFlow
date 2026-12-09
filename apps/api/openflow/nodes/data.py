"""Data processing nodes: JSON, CSV, text, regex, datetime, aggregation, dedup, variables, SQLite."""

from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
from datetime import UTC, datetime, timedelta
from typing import Any

from openflow.nodes.base import BaseNode, NodeContext, NodeField, NodeResult, NodeSpec
from openflow.security import resolve_safe_path


class JsonParseNode(BaseNode):
    spec = NodeSpec(
        type="data.json_parse",
        name="JSON Parser",
        category="data",
        description="Parses a JSON string into structured data or serializes data into JSON.",
        icon="Braces",
        color="#34D399",
        fields=[
            NodeField(name="mode", label="Mode", type="select", default="parse", options=["parse", "stringify"]),
            NodeField(name="source", label="Input Value", type="expression", required=True, default="{{ $input }}"),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        mode = str(ctx.config.get("mode", "parse"))
        src = ctx.config.get("source")
        if mode == "stringify":
            text = json.dumps(src, indent=2, default=str)
            return NodeResult(output={"json": text})
        if isinstance(src, (dict, list)):
            return NodeResult(output={"data": src})
        parsed = json.loads(str(src))
        return NodeResult(output={"data": parsed})


class CsvReaderNode(BaseNode):
    spec = NodeSpec(
        type="data.csv_read",
        name="CSV Reader",
        category="data",
        description="Parses CSV text or a sandboxed CSV file into a list of row objects.",
        icon="Table",
        color="#34D399",
        permissions=["filesystem"],
        fields=[
            NodeField(name="csv_text", label="CSV Text (optional)", type="text", default=""),
            NodeField(name="file_path", label="CSV File Path (optional, sandboxed)", type="string", default=""),
            NodeField(name="delimiter", label="Delimiter", type="string", default=","),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        delimiter = str(ctx.config.get("delimiter", ","))[:1] or ","
        csv_text = str(ctx.config.get("csv_text", ""))
        file_path = str(ctx.config.get("file_path", "")).strip()
        if file_path:
            safe_path = resolve_safe_path(file_path)
            csv_text = safe_path.read_text(encoding="utf-8")
            ctx.log(f"Loaded CSV from '{safe_path.name}'.")
        reader = csv.DictReader(io.StringIO(csv_text), delimiter=delimiter)
        rows = [dict(row) for row in reader]
        ctx.log(f"Parsed {len(rows)} CSV rows.")
        return NodeResult(output={"rows": rows, "count": len(rows), "columns": reader.fieldnames or []})


class CsvWriterNode(BaseNode):
    spec = NodeSpec(
        type="data.csv_write",
        name="CSV Writer",
        category="data",
        description="Converts a list of objects into CSV text and optionally writes it to a sandboxed file.",
        icon="FileSpreadsheet",
        color="#34D399",
        permissions=["filesystem"],
        fields=[
            NodeField(name="rows", label="Rows Array", type="expression", required=True, default="{{ $input.rows }}"),
            NodeField(name="file_path", label="Output File Path (optional, sandboxed)", type="string", default=""),
            NodeField(name="delimiter", label="Delimiter", type="string", default=","),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        rows = ctx.config.get("rows")
        if not isinstance(rows, list):
            raise ValueError("CSV Writer requires 'rows' to be a list of objects.")
        delimiter = str(ctx.config.get("delimiter", ","))[:1] or ","
        fieldnames: list[str] = []
        for r in rows:
            if isinstance(r, dict):
                for k in r:
                    if k not in fieldnames:
                        fieldnames.append(str(k))
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=fieldnames, delimiter=delimiter)
        if fieldnames:
            writer.writeheader()
            for r in rows:
                if isinstance(r, dict):
                    writer.writerow(r)
        csv_content = buf.getvalue()
        written_path = None
        file_path = str(ctx.config.get("file_path", "")).strip()
        if file_path:
            safe_path = resolve_safe_path(file_path)
            safe_path.parent.mkdir(parents=True, exist_ok=True)
            safe_path.write_text(csv_content, encoding="utf-8")
            written_path = str(safe_path)
            ctx.log(f"Wrote {len(rows)} rows to CSV '{safe_path.name}'.")
        return NodeResult(output={"csv": csv_content, "count": len(rows), "file_path": written_path})


class TextFormatNode(BaseNode):
    spec = NodeSpec(
        type="data.text_format",
        name="Text Formatter",
        category="data",
        description="Formats strings with templates, case conversion, trimming, or replacement.",
        icon="Type",
        color="#34D399",
        fields=[
            NodeField(name="template", label="Text / Template", type="text", required=True, default=""),
            NodeField(
                name="operation",
                label="Operation",
                type="select",
                default="none",
                options=["none", "trim", "upper", "lower", "title", "replace"],
            ),
            NodeField(name="find", label="Find (for replace)", type="string", default=""),
            NodeField(name="replace_with", label="Replace With", type="string", default=""),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        text = str(ctx.config.get("template", ""))
        op = str(ctx.config.get("operation", "none"))
        if op == "trim":
            text = text.strip()
        elif op == "upper":
            text = text.upper()
        elif op == "lower":
            text = text.lower()
        elif op == "title":
            text = text.title()
        elif op == "replace":
            text = text.replace(str(ctx.config.get("find", "")), str(ctx.config.get("replace_with", "")))
        return NodeResult(output={"text": text, "length": len(text)})


class RegexNode(BaseNode):
    spec = NodeSpec(
        type="data.regex",
        name="Regex Processor",
        category="data",
        description="Extracts matches or performs regex replacement on text.",
        icon="Regex",
        color="#34D399",
        fields=[
            NodeField(name="text", label="Input Text", type="text", required=True),
            NodeField(name="pattern", label="Regex Pattern", type="string", required=True),
            NodeField(name="mode", label="Mode", type="select", default="extract_all", options=["extract_all", "replace", "match"]),
            NodeField(name="replacement", label="Replacement (replace mode)", type="string", default=""),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        text = str(ctx.config.get("text", ""))
        pattern = str(ctx.config.get("pattern", ""))
        mode = str(ctx.config.get("mode", "extract_all"))
        compiled = re.compile(pattern)
        if mode == "replace":
            result = compiled.sub(str(ctx.config.get("replacement", "")), text)
            return NodeResult(output={"text": result})
        if mode == "match":
            m = compiled.search(text)
            return NodeResult(output={"matched": m is not None, "match": m.group(0) if m else None, "groups": list(m.groups()) if m else []})
        matches = compiled.findall(text)
        return NodeResult(output={"matches": matches, "count": len(matches)})


class DateTimeNode(BaseNode):
    spec = NodeSpec(
        type="data.datetime",
        name="Date & Time",
        category="data",
        description="Gets the current UTC timestamp, adds offsets, and formats dates.",
        icon="CalendarClock",
        color="#34D399",
        fields=[
            NodeField(name="input_iso", label="Input ISO Date (blank = now)", type="string", default=""),
            NodeField(name="offset_minutes", label="Offset (minutes)", type="number", default=0),
            NodeField(name="format", label="Output strftime Format", type="string", default="%Y-%m-%dT%H:%M:%SZ"),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        raw = str(ctx.config.get("input_iso", "")).strip()
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00")) if raw else datetime.now(UTC)
        offset = float(ctx.config.get("offset_minutes", 0))
        dt = dt + timedelta(minutes=offset)
        fmt = str(ctx.config.get("format", "%Y-%m-%dT%H:%M:%SZ"))
        return NodeResult(
            output={
                "iso": dt.isoformat(),
                "formatted": dt.strftime(fmt),
                "timestamp": int(dt.timestamp()),
            }
        )


class AggregateNode(BaseNode):
    spec = NodeSpec(
        type="data.aggregate",
        name="Data Aggregation",
        category="data",
        description="Computes count, sum, average, min, and max over a list of numbers or objects.",
        icon="Sigma",
        color="#34D399",
        fields=[
            NodeField(name="items", label="Items Array", type="expression", required=True, default="{{ $input.items }}"),
            NodeField(name="field", label="Numeric Field (optional)", type="string", default=""),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        items = ctx.config.get("items") or []
        if not isinstance(items, list):
            raise ValueError("Aggregate node expects a list.")
        field_name = str(ctx.config.get("field", "")).strip()
        nums: list[float] = []
        for item in items:
            raw = item.get(field_name) if (field_name and isinstance(item, dict)) else item
            if raw is not None and raw != "":
                nums.append(float(raw))
        count = len(items)
        total = sum(nums) if nums else 0.0
        avg = (total / len(nums)) if nums else 0.0
        return NodeResult(
            output={
                "count": count,
                "numeric_count": len(nums),
                "sum": total,
                "avg": avg,
                "min": min(nums) if nums else None,
                "max": max(nums) if nums else None,
            }
        )


class DeduplicateNode(BaseNode):
    spec = NodeSpec(
        type="data.deduplicate",
        name="Data Deduplication",
        category="data",
        description="Removes duplicate items from an array based on a key field or serialized value.",
        icon="CopyMinus",
        color="#34D399",
        fields=[
            NodeField(name="items", label="Items Array", type="expression", required=True, default="{{ $input.items }}"),
            NodeField(name="key_field", label="Key Field (optional)", type="string", default=""),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        items = ctx.config.get("items") or []
        if not isinstance(items, list):
            raise ValueError("Deduplicate node expects a list.")
        key_field = str(ctx.config.get("key_field", "")).strip()
        seen: set[str] = set()
        unique: list[Any] = []
        for item in items:
            key = str(item.get(key_field)) if (key_field and isinstance(item, dict)) else json.dumps(item, sort_keys=True, default=str)
            if key not in seen:
                seen.add(key)
                unique.append(item)
        return NodeResult(
            output={"items": unique, "count": len(unique), "removed": len(items) - len(unique)}
        )


class SetVariableNode(BaseNode):
    spec = NodeSpec(
        type="data.set_variable",
        name="Variable Assignment",
        category="data",
        description="Assigns a runtime variable accessible to downstream nodes via {{ $vars.<key> }}.",
        icon="Variable",
        color="#34D399",
        fields=[
            NodeField(name="key", label="Variable Key", type="string", required=True),
            NodeField(name="value", label="Value", type="expression", required=True),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        key = str(ctx.config.get("key", "")).strip()
        value = ctx.config.get("value")
        ctx.set_variable(key, value)
        ctx.log(f"Assigned runtime variable '{key}'.")
        return NodeResult(output={"key": key, "value": value})


class SqliteQueryNode(BaseNode):
    spec = NodeSpec(
        type="data.sqlite_query",
        name="SQLite Query",
        category="data",
        description="Runs a parameterized SQL query against a sandboxed local SQLite database file.",
        icon="Database",
        color="#34D399",
        permissions=["filesystem"],
        fields=[
            NodeField(name="db_path", label="SQLite File Path (sandboxed)", type="string", required=True, default="local.db"),
            NodeField(name="query", label="SQL Query (use ? placeholders)", type="text", required=True),
            NodeField(name="params", label="Parameters (JSON array)", type="json", default=[]),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        safe_path = resolve_safe_path(str(ctx.config.get("db_path", "")))
        safe_path.parent.mkdir(parents=True, exist_ok=True)
        query = str(ctx.config.get("query", "")).strip()
        params = ctx.config.get("params") or []
        if not isinstance(params, list):
            raise ValueError("SQLite params must be a JSON array.")

        conn = sqlite3.connect(str(safe_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        try:
            cursor = conn.execute(query, params)
            if cursor.description is not None:
                rows = [dict(row) for row in cursor.fetchall()]
                return NodeResult(output={"rows": rows, "count": len(rows)})
            conn.commit()
            return NodeResult(output={"rows_affected": cursor.rowcount})
        finally:
            conn.close()


DATA_NODES: list[BaseNode] = [
    JsonParseNode(),
    CsvReaderNode(),
    CsvWriterNode(),
    TextFormatNode(),
    RegexNode(),
    DateTimeNode(),
    AggregateNode(),
    DeduplicateNode(),
    SetVariableNode(),
    SqliteQueryNode(),
]
