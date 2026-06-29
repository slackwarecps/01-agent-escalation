from typing import Any
from src.agent.error_handler import permission_error, validation_error


ACCOUNTS = {
    "ACC-001": {"owner": "Fabão", "balance": 3200.00},
    "ACC-002": {"owner": "Maria", "balance": 1500.00},
}

TRANSACTIONS = {
    "ACC-001": [
        {"id": "TXN-9919", "date": "2026-06-20", "amount": -45.00, "desc": "Netflix"},
        {"id": "TXN-9920", "date": "2026-06-22", "amount": -120.00, "desc": "Grocery"},
        {"id": "TXN-9921", "date": "2026-06-25", "amount": -75.00, "desc": "Streaming Duplicate"},
        {"id": "TXN-9922", "date": "2026-06-25", "amount": -75.00, "desc": "Streaming Duplicate (duplicate)"},
    ],
    "ACC-002": [
        {"id": "TXN-9901", "date": "2026-06-18", "amount": 500.00, "desc": "Salary deposit"},
        {"id": "TXN-9902", "date": "2026-06-21", "amount": -200.00, "desc": "Rent payment"},
    ]
}


def get_account_balance(input_data: dict[str, Any]) -> dict[str, Any]:
    """Returns the CURRENT balance snapshot for a single account.

    Args:
        input_data: {"account_id": "ACC-001"}

    Returns:
        {"isError": false, "account_id": "ACC-001", "balance": 3200.00, "owner": "Fabão"}
        or error dict
    """
    account_id = input_data.get("account_id")

    if not account_id:
        return validation_error("account_id is required")

    if account_id == "ACC-TIMEOUT":
        return {
            "isError": True,
            "errorCategory": "transient",
            "isRetryable": True,
            "description": "Service temporarily unavailable. Please retry."
        }

    if account_id not in ACCOUNTS:
        return validation_error(f"Account '{account_id}' not found")

    account = ACCOUNTS[account_id]
    return {
        "isError": False,
        "account_id": account_id,
        "balance": account["balance"],
        "owner": account["owner"],
    }


def get_account_statement(input_data: dict[str, Any]) -> dict[str, Any]:
    """Returns a LIST OF PAST TRANSACTIONS for an account over a date range.

    Args:
        input_data: {"account_id": "ACC-001", "days": 30}

    Returns:
        {"isError": false, "account_id": "ACC-001", "transactions": [...]}
        or error dict
    """
    account_id = input_data.get("account_id")
    days = input_data.get("days", 30)

    if not account_id:
        return validation_error("account_id is required")

    if account_id == "ACC-TIMEOUT":
        return {
            "isError": True,
            "errorCategory": "transient",
            "isRetryable": True,
            "description": "Service temporarily unavailable. Please retry."
        }

    if account_id == "ACC-INVALID":
        return validation_error(f"Account '{account_id}' not found")

    if account_id not in ACCOUNTS:
        return permission_error(f"Account '{account_id}' does not belong to this session")

    if not (1 <= days <= 90):
        return validation_error(f"days must be between 1-90, got {days}")

    transactions = TRANSACTIONS.get(account_id, [])

    return {
        "isError": False,
        "account_id": account_id,
        "transactions": transactions,
        "days_requested": days,
    }
