"""AST-restricted safe expression and template evaluator (no eval/exec)."""

from __future__ import annotations

import ast
import operator
import re
from typing import Any

TEMPLATE_PATTERN = re.compile(r"\{\{\s*(.+?)\s*\}\}")
WHOLE_TEMPLATE_PATTERN = re.compile(r"^\s*\{\{\s*(.+?)\s*\}\}\s*$")


class ExpressionError(ValueError):
    """Raised when an expression is unsafe or invalid."""


SAFE_FUNCTIONS: dict[str, Any] = {
    "len": len,
    "str": str,
    "int": int,
    "float": float,
    "bool": bool,
    "abs": abs,
    "min": min,
    "max": max,
    "round": round,
    "lower": lambda s: str(s).lower(),
    "upper": lambda s: str(s).upper(),
    "trim": lambda s: str(s).strip(),
    "split": lambda s, sep=" ": str(s).split(sep),
    "join": lambda sep, items: str(sep).join(str(i) for i in items),
    "contains": lambda container, item: item in container if container is not None else False,
    "default": lambda val, fallback="": fallback if val in (None, "") else val,
    "keys": lambda d: list(d.keys()) if isinstance(d, dict) else [],
}

BIN_OPS: dict[type[ast.operator], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
}

UNARY_OPS: dict[type[ast.unaryop], Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
    ast.Not: operator.not_,
}

CMP_OPS: dict[type[ast.cmpop], Any] = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
}


def _normalize_dollar_vars(expr: str) -> str:
    """Convert $input, $vars, $nodes, $trigger into valid Python identifiers."""
    return re.sub(r"\$([A-Za-z_][A-Za-z0-9_]*)", r"__dollar_\1", expr)


def _eval_node(node: ast.AST, env: dict[str, Any], depth: int = 0) -> Any:
    if depth > 40:
        raise ExpressionError("Expression nesting limit exceeded.")

    if isinstance(node, ast.Expression):
        return _eval_node(node.body, env, depth + 1)

    if isinstance(node, ast.Constant):
        return node.value

    if isinstance(node, ast.Name):
        if node.id.startswith("__") and not node.id.startswith("__dollar_"):
            raise ExpressionError(f"Disallowed identifier: '{node.id}'.")
        if node.id in env:
            return env[node.id]
        if node.id in {"true", "True"}:
            return True
        if node.id in {"false", "False"}:
            return False
        if node.id in {"null", "None"}:
            return None
        return None

    if isinstance(node, ast.Attribute):
        if node.attr.startswith("_"):
            raise ExpressionError(f"Access to private/dunder attribute '{node.attr}' is forbidden.")
        target = _eval_node(node.value, env, depth + 1)
        if isinstance(target, dict):
            return target.get(node.attr)
        raise ExpressionError(f"Attribute access '{node.attr}' is only supported on mappings.")

    if isinstance(node, ast.Subscript):
        target = _eval_node(node.value, env, depth + 1)
        key = _eval_node(node.slice, env, depth + 1)
        if isinstance(target, dict):
            return target.get(key)
        if isinstance(target, (list, tuple, str)) and isinstance(key, int):
            if -len(target) <= key < len(target):
                return target[key]
            return None
        return None

    if isinstance(node, ast.BinOp):
        op_fn = BIN_OPS.get(type(node.op))
        if op_fn is None:
            raise ExpressionError(f"Unsupported binary operator: {type(node.op).__name__}.")
        left = _eval_node(node.left, env, depth + 1)
        right = _eval_node(node.right, env, depth + 1)
        return op_fn(left, right)

    if isinstance(node, ast.UnaryOp):
        op_fn = UNARY_OPS.get(type(node.op))
        if op_fn is None:
            raise ExpressionError(f"Unsupported unary operator: {type(node.op).__name__}.")
        return op_fn(_eval_node(node.operand, env, depth + 1))

    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            result: Any = True
            for val_node in node.values:
                result = _eval_node(val_node, env, depth + 1)
                if not result:
                    return result
            return result
        if isinstance(node.op, ast.Or):
            result = False
            for val_node in node.values:
                result = _eval_node(val_node, env, depth + 1)
                if result:
                    return result
            return result
        raise ExpressionError("Unsupported boolean operator.")

    if isinstance(node, ast.Compare):
        left = _eval_node(node.left, env, depth + 1)
        for op, comparator in zip(node.ops, node.comparators, strict=True):
            cmp_fn = CMP_OPS.get(type(op))
            if cmp_fn is None:
                raise ExpressionError(f"Unsupported comparison operator: {type(op).__name__}.")
            right = _eval_node(comparator, env, depth + 1)
            if not cmp_fn(left, right):
                return False
            left = right
        return True

    if isinstance(node, ast.IfExp):
        cond = _eval_node(node.test, env, depth + 1)
        return _eval_node(node.body if cond else node.orelse, env, depth + 1)

    if isinstance(node, ast.List):
        return [_eval_node(elt, env, depth + 1) for elt in node.elts]

    if isinstance(node, ast.Tuple):
        return tuple(_eval_node(elt, env, depth + 1) for elt in node.elts)

    if isinstance(node, ast.Dict):
        return {
            _eval_node(k, env, depth + 1): _eval_node(v, env, depth + 1)
            for k, v in zip(node.keys, node.values, strict=True)
            if k is not None
        }

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise ExpressionError("Only direct calls to allowlisted safe functions are permitted.")
        fn = SAFE_FUNCTIONS.get(node.func.id)
        if fn is None:
            raise ExpressionError(f"Function '{node.func.id}' is not allowlisted.")
        if node.keywords:
            raise ExpressionError("Keyword arguments are not supported in expressions.")
        args = [_eval_node(arg, env, depth + 1) for arg in node.args]
        return fn(*args)

    raise ExpressionError(f"Unsupported expression syntax: {type(node).__name__}.")


def evaluate_expression(expression: str, context: dict[str, Any]) -> Any:
    """Safely evaluate a single expression string against execution context."""
    if len(expression) > 2000:
        raise ExpressionError("Expression exceeds maximum allowed length (2000 chars).")

    normalized = _normalize_dollar_vars(expression.strip())
    try:
        tree = ast.parse(normalized, mode="eval")
    except SyntaxError as exc:
        raise ExpressionError(f"Invalid expression syntax: {exc.msg}") from exc

    env: dict[str, Any] = {}
    for k, v in context.items():
        if k.startswith("$"):
            env[f"__dollar_{k[1:]}"] = v
        else:
            env[k] = v

    return _eval_node(tree, env)


def resolve_templates(value: Any, context: dict[str, Any]) -> Any:
    """Recursively resolve {{ expression }} placeholders inside strings, lists, and dicts."""
    if isinstance(value, str):
        whole_match = WHOLE_TEMPLATE_PATTERN.match(value)
        if whole_match:
            return evaluate_expression(whole_match.group(1), context)

        def _replace(match: re.Match[str]) -> str:
            evaluated = evaluate_expression(match.group(1), context)
            return "" if evaluated is None else str(evaluated)

        return TEMPLATE_PATTERN.sub(_replace, value)

    if isinstance(value, list):
        return [resolve_templates(item, context) for item in value]

    if isinstance(value, dict):
        return {k: resolve_templates(v, context) for k, v in value.items()}

    return value
