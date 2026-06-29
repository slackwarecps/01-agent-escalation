import json
import logging
from typing import Any

from anthropic import Anthropic  # type: ignore

from src.agent.error_handler import retry_with_backoff
from src.hooks.business_rules import pre_tool_hook
from src.tools.registry import TOOL_SCHEMAS, execute_tool

logger = logging.getLogger(__name__)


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
        logger.debug(f"[Iteration {iteration}] Calling API with {len(messages)} messages")

        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=4096,
            tools=TOOL_SCHEMAS,
            messages=messages,
        )

        logger.debug(f"[Iteration {iteration}] stop_reason={response.stop_reason}")

        if response.stop_reason == "end_turn":
            logger.info("Agent response ready")
            return _extract_text(response)

        elif response.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": response.content})

            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    tool_name = block.name
                    tool_input = block.input

                    logger.info(f"→ Calling tool: [bold]{tool_name}[/bold] {json.dumps(tool_input)}")

                    intercepted = pre_tool_hook(tool_name, tool_input)
                    if intercepted:
                        result = intercepted
                        if result.get("escalated"):
                            logger.warning(
                                f"⚠ Escalation triggered for [bold]{tool_name}[/bold] "
                                f"— ref {result.get('reference_number')}"
                            )
                        else:
                            logger.warning(
                                f"✗ Hook blocked [bold]{tool_name}[/bold]: "
                                f"{result.get('description', '')}"
                            )
                    else:
                        result = retry_with_backoff(execute_tool, tool_name, tool_input)
                        if result.get("isError"):
                            logger.warning(
                                f"✗ Tool error [{result.get('errorCategory')}]: "
                                f"{result.get('description')}"
                            )
                        else:
                            logger.info(f"✓ Tool result: {json.dumps(result)}")

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result),
                        "is_error": result.get("isError", False),
                    })

            messages.append({"role": "user", "content": tool_results})

        else:
            logger.warning(f"Unexpected stop_reason={response.stop_reason}")
            return f"[Loop stopped: unexpected stop_reason={response.stop_reason}]"

    logger.warning(f"Loop exceeded max iterations ({max_iterations})")
    return "[Loop exceeded max iterations]"
