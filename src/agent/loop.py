import json
from typing import Any

from anthropic import Anthropic  # type: ignore

from src.agent.error_handler import retry_with_backoff
from src.hooks.business_rules import pre_tool_hook
from src.tools.registry import TOOL_SCHEMAS, execute_tool


def _extract_text(response: Any) -> str:
    """Extract final text response from Claude response object."""
    for block in response.content:
        if hasattr(block, "text"):
            return block.text
    return "[No text response from Claude]"


def run_agent(user_message: str, api_key: str | None = None) -> str:
    """Run the agentic loop with stop_reason controller.

    Args:
        user_message: User input message
        api_key: Optional Anthropic API key (uses env var if not provided)

    Returns:
        Final text response from Claude
    """
    client = Anthropic(api_key=api_key)
    messages: list[dict[str, Any]] = [{"role": "user", "content": user_message}]

    iteration = 0
    max_iterations = 10

    while iteration < max_iterations:
        iteration += 1

        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=4096,
            tools=TOOL_SCHEMAS,
            messages=messages,
        )

        if response.stop_reason == "end_turn":
            return _extract_text(response)

        elif response.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": response.content})

            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    tool_name = block.name
                    tool_input = block.input

                    intercepted = pre_tool_hook(tool_name, tool_input)
                    if intercepted:
                        result = intercepted
                    else:
                        result = retry_with_backoff(execute_tool, tool_name, tool_input)

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result),
                        "is_error": result.get("isError", False),
                    })

            messages.append({"role": "user", "content": tool_results})

        else:
            return f"[Loop stopped: unexpected stop_reason={response.stop_reason}]"

    return "[Loop exceeded max iterations]"
