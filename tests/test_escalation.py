from src.hooks.business_rules import pre_tool_hook, ESCALATION_THRESHOLD


class TestBusinessRulesHook:
    """Tests for business_rules.py pre_tool_hook"""

    def test_hook_below_threshold_transfer(self):
        result = pre_tool_hook("process_transfer", {
            "from_account": "ACC-001",
            "to_account": "ACC-002",
            "amount": 100.00
        })
        assert result is None  # Hook should not intercept

    def test_hook_above_threshold_transfer(self):
        result = pre_tool_hook("process_transfer", {
            "from_account": "ACC-001",
            "to_account": "ACC-002",
            "amount": 600.00
        })
        assert result is not None
        assert result["isError"]
        assert result["errorCategory"] == "business"
        assert not result["isRetryable"]
        assert result["escalated"]
        assert "reference_number" in result
        assert "ESC-" in result["reference_number"]
        assert "600.00" in result["description"]

    def test_hook_exactly_at_threshold_transfer(self):
        result = pre_tool_hook("process_transfer", {
            "from_account": "ACC-001",
            "to_account": "ACC-002",
            "amount": ESCALATION_THRESHOLD
        })
        assert result is None  # Should not escalate at threshold

    def test_hook_just_above_threshold_transfer(self):
        result = pre_tool_hook("process_transfer", {
            "from_account": "ACC-001",
            "to_account": "ACC-002",
            "amount": ESCALATION_THRESHOLD + 0.01
        })
        assert result is not None
        assert result["escalated"]

    def test_hook_below_threshold_refund(self):
        result = pre_tool_hook("request_refund", {
            "transaction_id": "TXN-9921",
            "amount": 50.00,
            "reason": "Test"
        })
        assert result is None  # Hook should not intercept

    def test_hook_above_threshold_refund(self):
        result = pre_tool_hook("request_refund", {
            "transaction_id": "TXN-9921",
            "amount": 1000.00,
            "reason": "Test"
        })
        assert result is not None
        assert result["isError"]
        assert result["escalated"]

    def test_hook_non_intercepted_tool(self):
        result = pre_tool_hook("get_account_balance", {
            "account_id": "ACC-001"
        })
        assert result is None  # Hook should not intercept read-only tools

    def test_escalation_reference_format(self):
        result = pre_tool_hook("process_transfer", {
            "from_account": "ACC-001",
            "to_account": "ACC-002",
            "amount": 1200.00
        })
        assert result is not None
        assert result["reference_number"].startswith("ESC-")
        assert len(result["reference_number"]) == 12  # "ESC-" + 8 hex chars
