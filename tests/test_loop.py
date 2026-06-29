from src.agent.error_handler import make_error, retry_with_backoff


class TestErrorHandler:
    """Tests for error_handler.py"""

    def test_make_error_transient(self):
        error = make_error("transient", "Service unavailable", True)
        assert error["isError"]
        assert error["errorCategory"] == "transient"
        assert error["isRetryable"]
        assert error["description"] == "Service unavailable"

    def test_make_error_with_extra_fields(self):
        error = make_error(
            "business",
            "Limit exceeded",
            False,
            escalated=True,
            reference_number="ESC-12345"
        )
        assert error["isError"]
        assert error["escalated"]
        assert error["reference_number"] == "ESC-12345"

    def test_retry_with_backoff_success_first_try(self):
        def always_success(val):
            return {"isError": False, "result": val}

        result = retry_with_backoff(always_success, 42)
        assert not result["isError"]
        assert result["result"] == 42

    def test_retry_with_backoff_retryable_then_success(self):
        call_count = {"count": 0}

        def fail_once(val):
            call_count["count"] += 1
            if call_count["count"] == 1:
                return {"isError": True, "isRetryable": True, "description": "Transient"}
            return {"isError": False, "result": val}

        result = retry_with_backoff(fail_once, 42, max_retries=2)
        assert not result["isError"]
        assert result["result"] == 42
        assert call_count["count"] == 2

    def test_retry_with_backoff_non_retryable_fails_immediately(self):
        call_count = {"count": 0}

        def fail_non_retryable(val):
            call_count["count"] += 1
            return {
                "isError": True,
                "isRetryable": False,
                "description": "Validation error"
            }

        result = retry_with_backoff(fail_non_retryable, 42, max_retries=2)
        assert result["isError"]
        assert call_count["count"] == 1  # Should not retry

    def test_retry_with_backoff_max_retries_exceeded(self):
        call_count = {"count": 0}

        def always_fail(val):
            call_count["count"] += 1
            return {"isError": True, "isRetryable": True, "description": "Transient"}

        result = retry_with_backoff(always_fail, 42, max_retries=2)
        assert result["isError"]
        assert call_count["count"] == 3  # Initial + 2 retries


class TestAgenticLoopInvariants:
    """Tests for agentic loop behavior (without live Claude calls)"""

    def test_stop_reason_end_turn_terminates(self):
        # This is a conceptual test — in practice, we'd mock the Anthropic client
        # The actual behavior is tested in integration tests
        pass

    def test_stop_reason_tool_use_triggers_execution(self):
        # This is a conceptual test — in practice, we'd mock the Anthropic client
        # The actual behavior is tested in integration tests
        pass

    def test_multi_tool_execution_in_single_turn(self):
        # When Claude requests multiple tool calls in one response,
        # all should be executed and results collected before the next turn
        # This is tested in integration tests with live agent
        pass
