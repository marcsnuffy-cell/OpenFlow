"""Example OpenFlow extension built with openflow_sdk."""

from __future__ import annotations

import math

from openflow_sdk import BaseNode, NodeContext, NodeField, NodeResult, NodeSpec


class TextStatsNode(BaseNode):
    spec = NodeSpec(
        type="ext.text_stats",
        name="Text Statistics",
        category="extension",
        description="Computes word count, character count, line count, and estimated reading time.",
        icon="BarChart3",
        color="#2DD4BF",
        permissions=["none"],
        fields=[
            NodeField(
                name="text",
                label="Input Text",
                type="text",
                required=True,
                placeholder="{{ $input.content }}",
            ),
            NodeField(
                name="words_per_minute",
                label="Reading Speed (WPM)",
                type="number",
                default=200,
            ),
        ],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        text = str(ctx.config.get("text", ""))
        wpm = max(int(ctx.config.get("words_per_minute", 200)), 50)
        words = [w for w in text.split() if w]
        lines = text.splitlines() if text else []
        reading_minutes = round(len(words) / wpm, 2) if words else 0.0
        ctx.log(f"Analyzed {len(words)} words across {len(lines)} lines.")
        return NodeResult(
            output={
                "words": len(words),
                "characters": len(text),
                "lines": len(lines),
                "reading_minutes": reading_minutes,
                "reading_seconds": int(math.ceil(reading_minutes * 60)),
            }
        )


def register_nodes() -> list[BaseNode]:
    return [TextStatsNode()]
