from typing import Any
from uuid import uuid4
from src.agent.error_handler import validation_error, permission_error, business_error


def process_transfer(input_data: dict[str, Any]) -> dict[str, Any]:
    """Executes an OUTGOING money transfer from one account to another.

    Args:
        input_data: {
            "from_account": "ACC-001",
            "to_account": "ACC-002",
            "amount": 100.00,
            "description": "Payment memo"
        }

    Returns:
        {"isError": false, "transaction_id": "TXN-XXXXX", "status": "completed"}
        or error dict (hook may intercept before this is called)
    """
    from_account = input_data.get("from_account")
    to_account = input_data.get("to_account")
    amount = input_data.get("amount")
    description = input_data.get("description", "Transfer")

    if not from_account:
        return validation_error("from_account is required")
    if not to_account:
        return validation_error("to_account is required")
    if amount is None:
        return validation_error("amount is required")

    if not isinstance(amount, (int, float)) or amount <= 0:
        return validation_error(f"amount must be positive number, got {amount}")

    from src.tools.account import ACCOUNTS
    if from_account not in ACCOUNTS:
        return permission_error(f"Account {from_account} does not belong to this session")
    if to_account not in ACCOUNTS:
        return validation_error(f"Destination account {to_account} not found")

    from_balance = ACCOUNTS[from_account]["balance"]
    if from_balance < amount:
        return business_error(f"Insufficient funds: ${from_balance:.2f} available, ${amount:.2f} requested")

    ACCOUNTS[from_account]["balance"] -= amount
    ACCOUNTS[to_account]["balance"] += amount

    txn_id = f"TXN-{uuid4().hex[:8].upper()}"

    return {
        "isError": False,
        "transaction_id": txn_id,
        "from_account": from_account,
        "to_account": to_account,
        "amount": amount,
        "description": description,
        "status": "completed",
    }


def request_refund(input_data: dict[str, Any]) -> dict[str, Any]:
    """Requests a REFUND for a specific past transaction.

    Args:
        input_data: {
            "transaction_id": "TXN-9921",
            "amount": 75.00,
            "reason": "Duplicate charge"
        }

    Returns:
        {"isError": false, "refund_id": "RFD-XXXXX", "status": "approved"}
        or error dict (hook may intercept before this is called)
    """
    transaction_id = input_data.get("transaction_id")
    amount = input_data.get("amount")
    reason = input_data.get("reason", "Refund request")

    if not transaction_id:
        return validation_error("transaction_id is required")
    if amount is None:
        return validation_error("amount is required")

    if not isinstance(amount, (int, float)) or amount <= 0:
        return validation_error(f"amount must be positive number, got {amount}")

    from src.tools.account import TRANSACTIONS, ACCOUNTS

    found = False
    for account_id, txns in TRANSACTIONS.items():
        for txn in txns:
            if txn["id"] == transaction_id:
                found = True
                if abs(txn["amount"]) < amount:
                    return validation_error(
                        f"Refund amount ${amount:.2f} exceeds original transaction ${abs(txn['amount']):.2f}"
                    )
                ACCOUNTS[account_id]["balance"] += amount
                break
        if found:
            break

    if not found:
        return validation_error(f"Transaction {transaction_id} not found")

    refund_id = f"RFD-{uuid4().hex[:8].upper()}"

    return {
        "isError": False,
        "refund_id": refund_id,
        "transaction_id": transaction_id,
        "amount": amount,
        "reason": reason,
        "status": "approved",
    }
