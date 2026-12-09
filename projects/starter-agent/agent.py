"""Minimal tool-calling AI agent using the Google GenAI Python SDK."""

from __future__ import annotations

import ast
import operator
import os
import sys
from datetime import datetime
from typing import Any, Callable

from dotenv import load_dotenv
from google import genai
from google.genai import types

MODEL = "gemini-2.5-flash"
MAX_STEPS = 8

_BINARY_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
}

_UNARY_OPS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _eval_math_node(node: ast.AST) -> float:
    """Safely evaluate an AST node containing basic arithmetic."""
    if isinstance(node, ast.Expression):
        return _eval_math_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_math_node(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPS:
        left = _eval_math_node(node.left)
        right = _eval_math_node(node.right)
        return _BINARY_OPS[type(node.op)](left, right)
    raise ValueError(f"Unsupported expression element: {type(node).__name__}")


def get_current_time() -> str:
    """Return the current local date and time in ISO-8601 format."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def calculate(expression: str) -> str:
    """Evaluate a basic arithmetic expression (e.g. '42 * 19 + 5')."""
    tree = ast.parse(expression, mode="eval")
    result = _eval_math_node(tree)
    return str(int(result) if result.is_integer() else result)


TOOLS: dict[str, Callable[..., Any]] = {
    "get_current_time": get_current_time,
    "calculate": calculate,
}


def execute_tool(name: str, args: dict[str, Any] | None) -> dict[str, Any]:
    """Run a registered tool by name and return a structured result payload."""
    fn = TOOLS.get(name)
    if fn is None:
        return {"error": f"Unknown tool: {name}"}
    try:
        return {"result": fn(**(args or {}))}
    except Exception as exc:  # Return errors to the model so it can self-correct.
        return {"error": str(exc)}


def run_agent(prompt: str) -> str:
    """Run the agent loop until the model produces a final text response."""
    load_dotenv()
    if not os.getenv("GEMINI_API_KEY"):
        raise RuntimeError("GEMINI_API_KEY is not set. Copy .env.example to .env and add your key.")

    client = genai.Client()
    contents: list[types.Content] = [
        types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
    ]
    config = types.GenerateContentConfig(
        system_instruction=(
            "You are a concise, helpful AI agent. Use your tools whenever accurate "
            "time or math calculations are needed."
        ),
        tools=list(TOOLS.values()),
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )

    for step in range(1, MAX_STEPS + 1):
        response = client.models.generate_content(
            model=MODEL,
            contents=contents,
            config=config,
        )

        if not response.function_calls:
            return response.text or ""

        contents.append(response.candidates[0].content)
        tool_parts: list[types.Part] = []

        for call in response.function_calls:
            args = dict(call.args) if call.args else {}
            print(f"[step {step}] calling {call.name}({args})")
            payload = execute_tool(call.name, args)
            tool_parts.append(
                types.Part.from_function_response(name=call.name, response=payload)
            )

        contents.append(types.Content(role="tool", parts=tool_parts))

    raise RuntimeError(f"Agent reached max steps ({MAX_STEPS}) without a final answer.")


def main() -> None:
    """CLI entry point for the starter agent."""
    prompt = " ".join(sys.argv[1:]).strip() or "What time is it, and what is 42 * 19?"
    print(run_agent(prompt))


if __name__ == "__main__":
    main()
