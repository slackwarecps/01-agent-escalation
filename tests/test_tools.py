import pytest
from src.tools.account import get_account_balance, get_account_statement
from src.tools.transactions import process_transfer, request_refund


class TestAccountTools:
    """Tests for account.py tools"""

    def test_get_balance_success(self):
        result = get_account_balance({"account_id": "ACC-001"})
        assert not result["isError"]
        assert result["account_id"] == "ACC-001"
        assert result["balance"] == 3200.00
        assert result["owner"] == "Fabão"

    def test_get_balance_missing_account_id(self):
        result = get_account_balance({})
        assert result["isError"]
        assert result["errorCategory"] == "validation"
        assert not result["isRetryable"]

    def test_get_balance_not_found(self):
        result = get_account_balance({"account_id": "ACC-INVALID"})
        assert result["isError"]
        assert result["errorCategory"] == "validation"

    def test_get_balance_timeout(self):
        result = get_account_balance({"account_id": "ACC-TIMEOUT"})
        assert result["isError"]
        assert result["errorCategory"] == "transient"
        assert result["isRetryable"]

    def test_get_statement_success(self):
        result = get_account_statement({"account_id": "ACC-001", "days": 30})
        assert not result["isError"]
        assert result["account_id"] == "ACC-001"
        assert len(result["transactions"]) == 4
        assert result["days_requested"] == 30

    def test_get_statement_default_days(self):
        result = get_account_statement({"account_id": "ACC-001"})
        assert not result["isError"]
        assert result["days_requested"] == 30

    def test_get_statement_invalid_days_range(self):
        result = get_account_statement({"account_id": "ACC-001", "days": 100})
        assert result["isError"]
        assert result["errorCategory"] == "validation"

    def test_get_statement_not_found(self):
        result = get_account_statement({"account_id": "ACC-INVALID"})
        assert result["isError"]
        assert result["errorCategory"] == "validation"


class TestTransactionTools:
    """Tests for transactions.py tools"""

    def test_process_transfer_success(self):
        result = process_transfer({
            "from_account": "ACC-001",
            "to_account": "ACC-002",
            "amount": 100.00,
            "description": "Test payment"
        })
        assert not result["isError"]
        assert result["status"] == "completed"
        assert "transaction_id" in result

    def test_process_transfer_missing_params(self):
        result = process_transfer({"from_account": "ACC-001"})
        assert result["isError"]
        assert result["errorCategory"] == "validation"

    def test_process_transfer_invalid_amount(self):
        result = process_transfer({
            "from_account": "ACC-001",
            "to_account": "ACC-002",
            "amount": -50.00
        })
        assert result["isError"]
        assert result["errorCategory"] == "validation"

    def test_process_transfer_insufficient_funds(self):
        result = process_transfer({
            "from_account": "ACC-001",
            "to_account": "ACC-002",
            "amount": 9999.00
        })
        assert result["isError"]
        assert result["errorCategory"] == "business"

    def test_process_transfer_invalid_from_account(self):
        result = process_transfer({
            "from_account": "ACC-INVALID",
            "to_account": "ACC-002",
            "amount": 100.00
        })
        assert result["isError"]
        assert result["errorCategory"] == "permission"

    def test_process_transfer_invalid_to_account(self):
        result = process_transfer({
            "from_account": "ACC-001",
            "to_account": "ACC-INVALID",
            "amount": 100.00
        })
        assert result["isError"]
        assert result["errorCategory"] == "validation"

    def test_request_refund_success(self):
        result = request_refund({
            "transaction_id": "TXN-9921",
            "amount": 75.00,
            "reason": "Duplicate charge"
        })
        assert not result["isError"]
        assert result["status"] == "approved"
        assert "refund_id" in result

    def test_request_refund_missing_params(self):
        result = request_refund({"transaction_id": "TXN-9921"})
        assert result["isError"]
        assert result["errorCategory"] == "validation"

    def test_request_refund_amount_exceeds_original(self):
        result = request_refund({
            "transaction_id": "TXN-9921",
            "amount": 999.00,
            "reason": "Test"
        })
        assert result["isError"]
        assert result["errorCategory"] == "validation"

    def test_request_refund_transaction_not_found(self):
        result = request_refund({
            "transaction_id": "TXN-INVALID",
            "amount": 50.00,
            "reason": "Test"
        })
        assert result["isError"]
        assert result["errorCategory"] == "validation"
