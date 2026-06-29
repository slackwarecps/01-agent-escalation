import logging
from typing import Any, Optional
from uuid import uuid4

logger = logging.getLogger(__name__)

ESCALATION_THRESHOLD = 500.00  # USD


def pre_tool_hook(tool_name: str, tool_input: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Intercepts tool calls BEFORE execution to enforce business rules.

    Returns an error payload to short-circuit tool execution,
    or None to allow the tool to proceed normally.

    Args:
        tool_name: Name of the tool being called
        tool_input: Input dict for the tool

    Returns:
        Error dict (short-circuits execution) or None (proceed normally)
    """
    if tool_name in ("process_transfer", "request_refund"):
        amount = tool_input.get("amount", 0)
        logger.debug(
            f"Pre-tool hook: checking {tool_name} amount={amount}"
        )
        if amount > ESCALATION_THRESHOLD:
            ref_id = f"ESC-{uuid4().hex[:8].upper()}"
            logger.warning(
                f"Escalation: amount {amount} > threshold "
                f"{ESCALATION_THRESHOLD} — ref {ref_id}"
            )
            return {
                "isError": True,
                "errorCategory": "business",
                "isRetryable": False,
                "escalated": True,
                "reference_number": ref_id,
                "description": (
                    f"This operation (${amount:.2f}) exceeds the ${ESCALATION_THRESHOLD:.2f} "
                    f"automated authorization limit. The request has been escalated to a "
                    f"human agent. Reference number: {ref_id}. "
                    f"A specialist will contact you within 2 business hours."
                ),
            }

    if tool_name in ("process_transfer", "request_refund"):
        logger.debug(f"Pre-tool hook: allowing {tool_name}")
    return None
