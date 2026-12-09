# Extension Development Guide

OpenFlow supports authoring custom local nodes using `packages/extension-sdk`.

## Structure of an Extension

Create a folder inside `./extensions/<your-extension-id>/`:

```text
extensions/
  my-custom-node/
    extension.json
    node.py
```

### `extension.json`

```json
{
  "id": "my-custom-node",
  "name": "My Custom Node",
  "version": "0.1.0",
  "description": "What this node does",
  "author": "Your Name",
  "compatible_api": ">=0.1.0",
  "permissions": ["none"],
  "entrypoint": "node.py"
}
```

Valid `permissions` values: `"none"`, `"network"`, `"filesystem"`, `"credentials"`.

### `node.py`

```python
from openflow_sdk import BaseNode, NodeContext, NodeField, NodeResult, NodeSpec


class UpperReverseNode(BaseNode):
    spec = NodeSpec(
        type="ext.upper_reverse",
        name="Upper & Reverse",
        category="extension",
        description="Uppercases and reverses a string.",
        fields=[NodeField(name="text", label="Text", type="string", required=True)],
    )

    async def execute(self, ctx: NodeContext) -> NodeResult:
        text = str(ctx.config.get("text", ""))
        return NodeResult(output={"result": text.upper()[::-1]})


def register_nodes() -> list[BaseNode]:
    return [UpperReverseNode()]
```

## Testing Your Extension

Use `test_node_sync` from `openflow_sdk`:

```python
from openflow_sdk import test_node_sync
from node import UpperReverseNode

res, logs = test_node_sync(UpperReverseNode(), {"text": "openflow"})
assert res.output["result"] == "WOLFNEPO"
```

Reload extensions from the **Extensions** page in the UI or restart the API server.
