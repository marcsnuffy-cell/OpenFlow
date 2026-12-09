"""Network nodes: HTTP Request, Webhook Response, RSS Reader, Download File."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any

import httpx

from openflow.nodes.base import BaseNode, NodeContext, NodeField, NodeResult, NodeSpec
from openflow.security import resolve_safe_path, validate_outbound_url


class HttpRequestNode(BaseNode):
    spec = NodeSpec(
        type="network.http_request",
        name="HTTP Request",
        category="network",
        description="Performs an HTTP/REST request with SSRF protection, optional credential auth, and JSON/text parsing.",
        icon="Globe",
        color="#38BDF8",
        permissions=["network"],
        fields=[
            NodeField(
                name="method",
                label="Method",
                type="select",
                default="GET",
                options=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"],
            ),
            NodeField(name="url", label="URL", type="string", required=True, placeholder="https://api.example.com/data"),
            NodeField(name="headers", label="Headers (JSON)", type="json", default={}),
            NodeField(name="query_params", label="Query Params (JSON)", type="json", default={}),
            NodeField(name="body", label="JSON Body (optional)", type="json", default=None),
            NodeField(name="credential_name", label="Auth Credential (optional)", type="credential", default=""),
            NodeField(name="timeout_seconds", label="Timeout (seconds)", type="number", default=15),
            NodeField(name="fail_on_status", label="Fail on HTTP >= 400", type="boolean", default=False),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        url = validate_outbound_url(str(ctx.config.get("url", "")))
        method = str(ctx.config.get("method", "GET")).upper()
        headers = dict(ctx.config.get("headers") or {})
        params = dict(ctx.config.get("query_params") or {})
        body = ctx.config.get("body")
        timeout = min(max(float(ctx.config.get("timeout_seconds", 15)), 1.0), 120.0)

        cred_name = str(ctx.config.get("credential_name", "")).strip()
        if cred_name:
            secrets = await ctx.get_credential(cred_name)
            if "token" in secrets:
                headers.setdefault("Authorization", f"Bearer {secrets['token']}")
            elif "api_key" in secrets:
                header_name = secrets.get("header_name", "X-API-Key")
                headers.setdefault(header_name, secrets["api_key"])

        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            resp = await client.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                json=body if (body is not None and method not in {"GET", "HEAD"}) else None,
            )

        ctx.log(f"{method} {url} -> HTTP {resp.status_code}")
        parsed_body: Any
        content_type = resp.headers.get("content-type", "")
        if "application/json" in content_type:
            try:
                parsed_body = resp.json()
            except ValueError:
                parsed_body = resp.text
        else:
            parsed_body = resp.text

        if ctx.config.get("fail_on_status") and resp.status_code >= 400:
            raise RuntimeError(f"HTTP {resp.status_code} from {url}")

        return NodeResult(
            output={
                "status_code": resp.status_code,
                "ok": 200 <= resp.status_code < 300,
                "headers": dict(resp.headers),
                "body": parsed_body,
                "url": str(resp.url),
            }
        )


class WebhookResponseNode(BaseNode):
    spec = NodeSpec(
        type="network.webhook_response",
        name="Webhook Response",
        category="network",
        description="Sets the custom HTTP status code and JSON body returned to a synchronous webhook caller.",
        icon="Reply",
        color="#38BDF8",
        fields=[
            NodeField(name="status_code", label="HTTP Status Code", type="number", default=200),
            NodeField(name="body", label="Response Body (JSON)", type="json", default={"ok": True}),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        status_code = int(ctx.config.get("status_code", 200))
        body = ctx.config.get("body", {"ok": True})
        ctx.log(f"Prepared webhook response (HTTP {status_code}).")
        return NodeResult(
            output={"status_code": status_code, "body": body},
            webhook_response={"status_code": status_code, "body": body},
        )


class RssReaderNode(BaseNode):
    spec = NodeSpec(
        type="network.rss_reader",
        name="RSS / Atom Reader",
        category="network",
        description="Fetches and parses an RSS 2.0 or Atom feed into structured items.",
        icon="Rss",
        color="#38BDF8",
        permissions=["network"],
        fields=[
            NodeField(name="url", label="Feed URL", type="string", required=True, placeholder="https://example.com/feed.xml"),
            NodeField(name="xml_content", label="Inline XML Override (for testing)", type="text", default=""),
            NodeField(name="limit", label="Max Items", type="number", default=20),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        limit = min(max(int(ctx.config.get("limit", 20)), 1), 200)
        xml_text = str(ctx.config.get("xml_content", "")).strip()
        if not xml_text:
            url = validate_outbound_url(str(ctx.config.get("url", "")))
            async with httpx.AsyncClient(timeout=15.0, follow_redirects=False) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                xml_text = resp.text

        root = ET.fromstring(xml_text)
        items: list[dict[str, str]] = []

        # RSS 2.0 <item>
        for item in root.findall(".//item")[:limit]:
            items.append(
                {
                    "title": (item.findtext("title") or "").strip(),
                    "link": (item.findtext("link") or "").strip(),
                    "published": (item.findtext("pubDate") or "").strip(),
                    "summary": (item.findtext("description") or "").strip(),
                }
            )

        # Atom <entry>
        if not items:
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            entries = root.findall(".//atom:entry", ns) or root.findall(".//entry")
            for entry in entries[:limit]:
                link_el = entry.find("atom:link", ns) or entry.find("link")
                link_href = link_el.attrib.get("href", "") if link_el is not None else ""
                items.append(
                    {
                        "title": (entry.findtext("atom:title", default="", namespaces=ns) or entry.findtext("title") or "").strip(),
                        "link": link_href.strip(),
                        "published": (entry.findtext("atom:updated", default="", namespaces=ns) or entry.findtext("updated") or "").strip(),
                        "summary": (entry.findtext("atom:summary", default="", namespaces=ns) or entry.findtext("summary") or "").strip(),
                    }
                )

        ctx.log(f"Parsed {len(items)} feed items.")
        return NodeResult(output={"items": items, "count": len(items)})


class DownloadFileNode(BaseNode):
    spec = NodeSpec(
        type="network.download_file",
        name="Download File",
        category="network",
        description="Downloads a remote file over HTTP(S) into a sandboxed local directory.",
        icon="Download",
        color="#38BDF8",
        permissions=["network", "filesystem"],
        fields=[
            NodeField(name="url", label="Download URL", type="string", required=True),
            NodeField(name="dest_path", label="Destination Path (sandboxed)", type="string", required=True, placeholder="downloads/file.bin"),
            NodeField(name="max_bytes", label="Max Size (bytes)", type="number", default=10485760),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        url = validate_outbound_url(str(ctx.config.get("url", "")))
        dest = resolve_safe_path(str(ctx.config.get("dest_path", "")))
        max_bytes = min(max(int(ctx.config.get("max_bytes", 10 * 1024 * 1024)), 1024), 100 * 1024 * 1024)
        dest.parent.mkdir(parents=True, exist_ok=True)

        total = 0
        async with (
            httpx.AsyncClient(timeout=30.0, follow_redirects=False) as client,
            client.stream("GET", url) as resp,
        ):
            resp.raise_for_status()
            with dest.open("wb") as fh:
                async for chunk in resp.aiter_bytes(chunk_size=16384):
                    total += len(chunk)
                    if total > max_bytes:
                        raise ValueError(f"Download exceeded max_bytes limit ({max_bytes} bytes).")
                    fh.write(chunk)

        ctx.log(f"Downloaded {total} bytes to '{dest.name}'.")
        return NodeResult(output={"file_path": str(dest), "bytes": total})


NETWORK_NODES: list[BaseNode] = [
    HttpRequestNode(),
    WebhookResponseNode(),
    RssReaderNode(),
    DownloadFileNode(),
]
