"""Optional AI integration nodes (Ollama local models & OpenAI-compatible endpoints)."""

from __future__ import annotations

import httpx

from openflow.nodes.base import BaseNode, NodeContext, NodeField, NodeResult, NodeSpec
from openflow.security import validate_outbound_url


class OllamaGenerateNode(BaseNode):
    spec = NodeSpec(
        type="ai.ollama",
        name="Local AI (Ollama)",
        category="ai",
        description="Optional: Sends a prompt to a local Ollama instance for summarization, classification, or extraction. No cloud API key required.",
        icon="Sparkles",
        color="#C084FC",
        permissions=["network"],
        is_optional=True,
        fields=[
            NodeField(name="base_url", label="Ollama Base URL", type="string", default="http://127.0.0.1:11434"),
            NodeField(name="model", label="Model Name", type="string", required=True, default="llama3.2:3b"),
            NodeField(name="system_prompt", label="System Prompt", type="text", default="You are a concise assistant."),
            NodeField(name="prompt", label="User Prompt", type="text", required=True),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        base_url = str(ctx.config.get("base_url", "http://127.0.0.1:11434")).rstrip("/")
        # Local Ollama explicitly runs on localhost; allow loopback for this node only when scheme is http/https
        url = validate_outbound_url(f"{base_url}/api/generate", allow_local_network=True)
        payload = {
            "model": str(ctx.config.get("model", "llama3.2:3b")),
            "system": str(ctx.config.get("system_prompt", "")),
            "prompt": str(ctx.config.get("prompt", "")),
            "stream": False,
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
        ctx.log(f"Ollama model '{payload['model']}' generated response.")
        return NodeResult(output={"response": data.get("response", ""), "model": payload["model"], "raw": data})


class OpenAICompatibleNode(BaseNode):
    spec = NodeSpec(
        type="ai.openai_compatible",
        name="OpenAI-Compatible LLM",
        category="ai",
        description="Optional: Calls any OpenAI-compatible chat completions endpoint (LM Studio, vLLM, llama.cpp, or external provider).",
        icon="Bot",
        color="#C084FC",
        credential_provider="openai_compatible",
        permissions=["network", "credentials"],
        is_optional=True,
        fields=[
            NodeField(name="base_url", label="API Base URL", type="string", required=True, default="https://api.openai.com/v1"),
            NodeField(name="model", label="Model", type="string", required=True, default="gpt-4o-mini"),
            NodeField(name="credential_name", label="API Key Credential (optional for local servers)", type="credential", default=""),
            NodeField(name="system_prompt", label="System Prompt", type="text", default=""),
            NodeField(name="prompt", label="Prompt", type="text", required=True),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        base_url = str(ctx.config.get("base_url", "")).rstrip("/")
        url = validate_outbound_url(f"{base_url}/chat/completions")
        headers = {"Content-Type": "application/json"}
        cred_name = str(ctx.config.get("credential_name", "")).strip()
        if cred_name:
            secrets = await ctx.get_credential(cred_name)
            api_key = secrets.get("api_key") or secrets.get("token")
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"

        messages = []
        sys_prompt = str(ctx.config.get("system_prompt", "")).strip()
        if sys_prompt:
            messages.append({"role": "system", "content": sys_prompt})
        messages.append({"role": "user", "content": str(ctx.config.get("prompt", ""))})

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                url,
                headers=headers,
                json={"model": str(ctx.config.get("model", "")), "messages": messages},
            )
            resp.raise_for_status()
            data = resp.json()

        content = ""
        choices = data.get("choices") or []
        if choices:
            content = choices[0].get("message", {}).get("content", "")
        ctx.log("OpenAI-compatible completion succeeded.")
        return NodeResult(output={"response": content, "model": ctx.config.get("model"), "usage": data.get("usage")})


AI_NODES: list[BaseNode] = [
    OllamaGenerateNode(),
    OpenAICompatibleNode(),
]
