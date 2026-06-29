from typing import Any, Callable
from src.tools.account import get_account_balance, get_account_statement
from src.tools.transactions import process_transfer, request_refund


TOOL_SCHEMAS = [
    {
        "name": "get_account_balance",
        "description": (
            "Returns the CURRENT balance snapshot for a single account at this exact moment. "
            "Use when the customer asks 'how much do I have', 'what is my balance', or needs "
            "a point-in-time balance to decide whether to proceed with a transaction. "
            "Returns only the current amount — does NOT include transaction history or past statements. "
            "For transaction history use get_account_statement instead."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "account_id": {
                    "type": "string",
                    "description": "Account identifier, e.g. 'ACC-001'"
                }
            },
            "required": ["account_id"]
        }
    },
    {
        "name": "get_account_statement",
        "description": (
            "Returns a LIST OF PAST TRANSACTIONS for an account over a date range. "
            "Use when the customer asks 'show my transactions', 'what did I spend last week', "
            "'find a charge from', or needs to investigate a specific past event. "
            "Does NOT return the current balance — for the current balance use get_account_balance instead. "
            "Returns up to 90 days of history."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "account_id": {
                    "type": "string",
                    "description": "Account identifier"
                },
                "days": {
                    "type": "integer",
                    "description": "Number of past days to retrieve (1-90)",
                    "default": 30
                }
            },
            "required": ["account_id"]
        }
    },
    {
        "name": "process_transfer",
        "description": (
            "Executes an OUTGOING money transfer from one account to another. "
            "Use when the customer explicitly wants to SEND money, pay a bill, or move funds. "
            "Amounts above $500 require human authorization and will be automatically escalated. "
            "Do NOT use for refunds — for reversing a transaction use request_refund instead."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "from_account": {
                    "type": "string"
                },
                "to_account": {
                    "type": "string"
                },
                "amount": {
                    "type": "number",
                    "description": "Amount in USD, must be > 0"
                },
                "description": {
                    "type": "string",
                    "description": "Payment memo"
                }
            },
            "required": ["from_account", "to_account", "amount"]
        }
    },
    {
        "name": "request_refund",
        "description": (
            "Requests a REFUND for a specific past transaction, crediting money BACK to the account. "
            "Use when the customer disputes a charge, reports an unauthorized transaction, "
            "or wants to reverse a specific payment identified by transaction_id. "
            "Amounts above $500 require human authorization and will be automatically escalated. "
            "Do NOT use to send new payments — for outgoing transfers use process_transfer instead."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "transaction_id": {
                    "type": "string",
                    "description": "ID of the transaction to refund"
                },
                "amount": {
                    "type": "number",
                    "description": "Refund amount in USD"
                },
                "reason": {
                    "type": "string",
                    "description": "Reason for the refund request"
                }
            },
            "required": ["transaction_id", "amount", "reason"]
        }
    }
]

TOOL_REGISTRY: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "get_account_balance": get_account_balance,
    "get_account_statement": get_account_statement,
    "process_transfer": process_transfer,
    "request_refund": request_refund,
}


def execute_tool(tool_name: str, tool_input: dict[str, Any]) -> dict[str, Any]:
    """Dispatch tool call to registered handler.

    Args:
        tool_name: Name of tool to execute
        tool_input: Input dict for the tool

    Returns:
        Result dict from the tool
    """
    if tool_name not in TOOL_REGISTRY:
        return {
            "isError": True,
            "errorCategory": "validation",
            "isRetryable": False,
            "description": f"Tool '{tool_name}' not found"
        }

    handler = TOOL_REGISTRY[tool_name]
    return handler(tool_input)
