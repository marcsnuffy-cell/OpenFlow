"""Tests for AST-safe expression evaluation and injection resistance."""

from __future__ import annotations

import pytest

from openflow.expressions import ExpressionError, evaluate_expression, resolve_templates


def test_safe_expression_and_template_resolution() -> None:
    ctx = {
        "$input": {"user": {"name": "  Ada  "}, "score": 42, "tags": ["a", "b"]},
        "$vars": {"env": "local"},
    }
    assert evaluate_expression("upper(trim($input.user.name))", ctx) == "ADA"
    assert evaluate_expression("$input.score * 2 + 1", ctx) == 85
    assert evaluate_expression("len($input.tags) == 2 and $vars.env == 'local'", ctx) is True

    resolved = resolve_templates(
        {
            "greeting": "Hi {{ trim($input.user.name) }} ({{ $vars.env }})",
            "exact_number": "{{ $input.score }}",
        },
        ctx,
    )
    assert resolved["greeting"] == "Hi Ada (local)"
    assert resolved["exact_number"] == 42


@pytest.mark.parametrize(
    "payload",
    [
        "__import__('os').system('echo pwned')",
        "().__class__.__base__.__subclasses__()",
        "open('/etc/passwd').read()",
        "(lambda x: x)(1)",
        "eval('1+1')",
    ],
)
def test_blocks_unsafe_python_expressions(payload: str) -> None:
    with pytest.raises(ExpressionError):
        evaluate_expression(payload, {"$input": {}})
