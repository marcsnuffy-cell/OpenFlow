"""Productivity integrations: Discord, Slack, Telegram, SMTP Email, and GitHub API."""

from __future__ import annotations

import asyncio
import smtplib
from email.message import EmailMessage

import httpx

from openflow.nodes.base import BaseNode, NodeContext, NodeField, NodeResult, NodeSpec
from openflow.security import validate_outbound_url


class DiscordWebhookNode(BaseNode):
    spec = NodeSpec(
        type="productivity.discord_webhook",
        name="Discord Webhook",
        category="productivity",
        description="Posts a formatted message to a Discord channel via an authorized webhook URL.",
        icon="MessageSquare",
        color="#818CF8",
        credential_provider="discord",
        permissions=["network", "credentials"],
        fields=[
            NodeField(name="credential_name", label="Discord Credential (webhook_url)", type="credential", required=False),
            NodeField(name="webhook_url", label="Webhook URL (or store in credential)", type="string", default=""),
            NodeField(name="content", label="Message Content", type="text", required=True),
            NodeField(name="username", label="Bot Username (optional)", type="string", default="OpenFlow"),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        url = str(ctx.config.get("webhook_url", "")).strip()
        cred_name = str(ctx.config.get("credential_name", "")).strip()
        if cred_name:
            secrets = await ctx.get_credential(cred_name)
            url = secrets.get("webhook_url", url)
        url = validate_outbound_url(url)

        payload = {
            "content": str(ctx.config.get("content", ""))[:2000],
            "username": str(ctx.config.get("username", "OpenFlow")),
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
        ctx.log(f"Sent Discord notification (HTTP {resp.status_code}).")
        return NodeResult(output={"sent": True, "status_code": resp.status_code})


class SlackWebhookNode(BaseNode):
    spec = NodeSpec(
        type="productivity.slack_webhook",
        name="Slack Webhook",
        category="productivity",
        description="Sends a message to Slack using an Incoming Webhook URL.",
        icon="Hash",
        color="#818CF8",
        credential_provider="slack",
        permissions=["network", "credentials"],
        fields=[
            NodeField(name="credential_name", label="Slack Credential (webhook_url)", type="credential", required=False),
            NodeField(name="webhook_url", label="Webhook URL", type="string", default=""),
            NodeField(name="text", label="Message Text", type="text", required=True),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        url = str(ctx.config.get("webhook_url", "")).strip()
        cred_name = str(ctx.config.get("credential_name", "")).strip()
        if cred_name:
            secrets = await ctx.get_credential(cred_name)
            url = secrets.get("webhook_url", url)
        url = validate_outbound_url(url)

        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json={"text": str(ctx.config.get("text", ""))})
            resp.raise_for_status()
        ctx.log(f"Sent Slack message (HTTP {resp.status_code}).")
        return NodeResult(output={"sent": True, "status_code": resp.status_code})


class TelegramSendNode(BaseNode):
    spec = NodeSpec(
        type="productivity.telegram_send",
        name="Telegram Bot Message",
        category="productivity",
        description="Sends a message through the official Telegram Bot API.",
        icon="Send",
        color="#818CF8",
        credential_provider="telegram",
        permissions=["network", "credentials"],
        fields=[
            NodeField(name="credential_name", label="Telegram Credential (bot_token)", type="credential", required=True),
            NodeField(name="chat_id", label="Chat ID", type="string", required=True),
            NodeField(name="text", label="Message Text", type="text", required=True),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        secrets = await ctx.get_credential(str(ctx.config.get("credential_name", "")))
        token = secrets.get("bot_token") or secrets.get("token")
        if not token:
            raise ValueError("Telegram credential must contain 'bot_token'.")
        url = validate_outbound_url(f"https://api.telegram.org/bot{token}/sendMessage")
        payload = {"chat_id": str(ctx.config.get("chat_id", "")), "text": str(ctx.config.get("text", ""))}
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
        ctx.log("Sent Telegram message.")
        return NodeResult(output={"sent": True, "response": data})


class SmtpEmailNode(BaseNode):
    spec = NodeSpec(
        type="productivity.smtp_email",
        name="SMTP Email",
        category="productivity",
        description="Sends an email via an authenticated SMTP server using TLS/STARTTLS.",
        icon="Mail",
        color="#818CF8",
        credential_provider="smtp",
        permissions=["network", "credentials"],
        fields=[
            NodeField(name="credential_name", label="SMTP Credential (host, port, username, password)", type="credential", required=True),
            NodeField(name="to", label="Recipient Email", type="string", required=True),
            NodeField(name="subject", label="Subject", type="string", required=True),
            NodeField(name="body", label="Message Body", type="text", required=True),
            NodeField(name="from_email", label="From Email (optional)", type="string", default=""),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        secrets = await ctx.get_credential(str(ctx.config.get("credential_name", "")))
        host = secrets.get("host", "")
        port = int(secrets.get("port", 587))
        username = secrets.get("username", "")
        password = secrets.get("password", "")
        if not host:
            raise ValueError("SMTP credential must include 'host'.")

        msg = EmailMessage()
        msg["From"] = str(ctx.config.get("from_email") or username or "openflow@localhost")
        msg["To"] = str(ctx.config.get("to", ""))
        msg["Subject"] = str(ctx.config.get("subject", ""))
        msg.set_content(str(ctx.config.get("body", "")))

        def _send() -> None:
            with smtplib.SMTP(host, port, timeout=15) as server:
                server.ehlo()
                if port != 25:
                    server.starttls()
                    server.ehlo()
                if username and password:
                    server.login(username, password)
                server.send_message(msg)

        await asyncio.to_thread(_send)
        ctx.log(f"Sent email to {msg['To']}.")
        return NodeResult(output={"sent": True, "to": msg["To"], "subject": msg["Subject"]})


class GitHubApiNode(BaseNode):
    spec = NodeSpec(
        type="productivity.github_api",
        name="GitHub API",
        category="productivity",
        description="Queries GitHub REST API endpoints (issues, releases, repo activity) with optional Personal Access Token.",
        icon="Github",
        color="#818CF8",
        credential_provider="github",
        permissions=["network", "credentials"],
        fields=[
            NodeField(name="endpoint", label="API Path", type="string", required=True, placeholder="/repos/owner/repo/events"),
            NodeField(name="method", label="Method", type="select", default="GET", options=["GET", "POST", "PATCH"]),
            NodeField(name="credential_name", label="GitHub Token Credential (optional for public repos)", type="credential", default=""),
            NodeField(name="body", label="JSON Body (for POST/PATCH)", type="json", default=None),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        endpoint = str(ctx.config.get("endpoint", "")).strip()
        if not endpoint.startswith("/"):
            endpoint = "/" + endpoint
        url = validate_outbound_url(f"https://api.github.com{endpoint}")
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "OpenFlow/0.1.0",
        }
        cred_name = str(ctx.config.get("credential_name", "")).strip()
        if cred_name:
            secrets = await ctx.get_credential(cred_name)
            token = secrets.get("token") or secrets.get("api_key")
            if token:
                headers["Authorization"] = f"Bearer {token}"

        method = str(ctx.config.get("method", "GET")).upper()
        body = ctx.config.get("body")
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.request(
                method,
                url,
                headers=headers,
                json=body if (body is not None and method != "GET") else None,
            )
            resp.raise_for_status()
            data = resp.json()
        ctx.log(f"GitHub {method} {endpoint} -> HTTP {resp.status_code}")
        return NodeResult(output={"status_code": resp.status_code, "data": data})


PRODUCTIVITY_NODES: list[BaseNode] = [
    DiscordWebhookNode(),
    SlackWebhookNode(),
    TelegramSendNode(),
    SmtpEmailNode(),
    GitHubApiNode(),
]
