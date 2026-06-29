# Exercise 1: Build a Multi-Tool Agent with Escalation Logic

**Certification:** Claude Certified Architect – Foundations  
**Domains:** Domain 1 (Agentic Architecture), Domain 2 (Tool Design & MCP), Domain 5 (Context Management & Reliability)

---

## Overview

This exercise implements a **banking assistant agent** that demonstrates the five core agentic patterns tested on the certification exam:

1. ✅ **Correct `stop_reason` loop termination** — Agent respects Claude's stop_reason signals
2. ✅ **Tool boundary design** — 4 tools with precise descriptions to prevent selection confusion
3. ✅ **Structured error taxonomy** — Error categories (transient, validation, permission, business) with retry semantics
4. ✅ **Programmatic business-rule hooks** — Pre-tool interceptor enforces $500 escalation threshold
5. ✅ **Multi-concern decomposition** — Agent handles requests combining multiple tool calls

---

## Setup

### Prerequisites

- Python 3.11+
- Anthropic API key

### Installation

```bash
# Create virtual environment
python -m venv venv

# Activate venv
source venv/bin/activate  # macOS/Linux
# or: venv\Scripts\activate  (Windows)

# Install dependencies
pip install -r requirements.txt

# Set API key (create .env file or export)
cp .env.example .env
# Edit .env with your ANTHROPIC_API_KEY

# Or export directly:
export ANTHROPIC_API_KEY=sk-ant-...
```

### Project Structure

```
01-agent-escalation/
├── src/
│   ├── agent/
│   │   ├── loop.py          # Agentic loop with stop_reason controller
│   │   └── error_handler.py # Error taxonomy + retry logic
│   ├── tools/
│   │   ├── account.py       # get_account_balance, get_account_statement
│   │   ├── transactions.py  # process_transfer, request_refund
│   │   └── registry.py      # TOOL_SCHEMAS + dispatcher
│   ├── hooks/
│   │   └── business_rules.py # pre_tool_hook interceptor ($500 threshold)
│   └── main.py              # CLI entry point
├── tests/
│   ├── test_tools.py        # Unit tests for tools
│   ├── test_escalation.py   # Hook + escalation threshold tests
│   └── test_loop.py         # Error handler + loop invariants
├── spec-docs/
│   ├── SDD.md               # Software Design Document
│   └── PLAN.md              # Implementation plan
└── README.md                # This file
```

---

## Exercise Mapping

| Exercise Step | Implementation | File |
|---|---|---|
| **Step 1** — Define 3-4 MCP tools with clear descriptions | 4 banking tools with differentiated descriptions | `src/tools/{account,transactions}.py` + `src/tools/registry.py` |
| **Step 2** — Implement agentic loop checking stop_reason | Loop terminates on "end_turn", continues on "tool_use" | `src/agent/loop.py` |
| **Step 3** — Add structured error responses | 4 error categories with isRetryable semantics | `src/agent/error_handler.py` |
| **Step 4** — Implement programmatic hook for business rules | Pre-tool hook intercepts transfers > $500 | `src/hooks/business_rules.py` |
| **Step 5** — Test multi-concern messages | Agent handles "balance + transactions + refund" in one turn | `tests/test_escalation.py` |

---

## Running the Agent

### Scenario 1 — Simple Balance Query

```bash
python src/main.py "What is the balance of account ACC-001?"
```

**Expected:** 1 tool call → single `end_turn` response

---

### Scenario 2 — Multi-Concern Request

```bash
python src/main.py "Check my balance, show last 5 transactions, and refund transaction TXN-9921 for $75 because it was charged twice."
```

**Expected:**  
- 3 tool calls in single turn: `get_account_balance`, `get_account_statement`, `request_refund`
- Single synthesized response covering all three concerns

---

### Scenario 3 — Escalation Hook

```bash
python src/main.py "Please transfer $1,200 from ACC-001 to ACC-002"
```

**Expected:**  
- `pre_tool_hook` intercepts (amount > $500)
- Returns escalation payload with reference number (ESC-XXXXXXXX)
- Tool NEVER executes
- Claude explains escalation to user

---

### Scenario 4 — Transient Error with Retry

```bash
python src/main.py "Check balance for account ACC-TIMEOUT"
```

**Expected:**  
- Tool returns transient error
- Loop retries automatically (up to 2 times)
- Agent explains unavailability if all retries fail

---

### Scenario 5 — Validation Error (No Retry)

```bash
python src/main.py "Check balance for account ACC-INVALID"
```

**Expected:**  
- Tool returns validation error with isRetryable=false
- Loop does NOT retry
- Agent explains validation problem to user

---

## Running Tests

```bash
pytest tests/ -v
```

### Test Coverage

- **test_tools.py** — Unit tests for all 4 tools (success + error paths)
- **test_escalation.py** — Hook behavior at/above/below threshold
- **test_loop.py** — Error handler factory + retry backoff logic

---

## Mock Data

The agent uses in-memory mock data (no database required):

```python
ACCOUNTS = {
    "ACC-001": {"owner": "Fabão", "balance": 3200.00},
    "ACC-002": {"owner": "Maria", "balance": 1500.00},
}

TRANSACTIONS = {
    "ACC-001": [
        {"id": "TXN-9919", "date": "2026-06-20", "amount": -45.00, "desc": "Netflix"},
        {"id": "TXN-9920", "date": "2026-06-22", "amount": -120.00, "desc": "Grocery"},
        {"id": "TXN-9921", "date": "2026-06-25", "amount": -75.00, "desc": "Streaming Duplicate"},
        {"id": "TXN-9922", "date": "2026-06-25", "amount": -75.00, "desc": "Streaming Duplicate"},
    ]
}
```

---

## Architecture Highlights

### Agentic Loop (stop_reason Controller)

```python
while True:
    response = client.messages.create(...)

    if response.stop_reason == "end_turn":
        return final_response  # Loop terminates

    elif response.stop_reason == "tool_use":
        # Execute tools, collect results, loop continues

    else:
        return error  # Unexpected stop_reason
```

**Key Invariant:** `stop_reason` is the ONLY termination signal. No iteration counters, no text parsing.

---

### Escalation Hook (Business Rule Interceptor)

```python
def pre_tool_hook(tool_name: str, tool_input: dict) -> dict | None:
    if tool_name in ("process_transfer", "request_refund"):
        amount = tool_input.get("amount", 0)
        if amount > ESCALATION_THRESHOLD:
            return escalation_payload  # Short-circuit execution
    return None  # Proceed normally
```

**Key Property:** Tool NEVER executes if hook returns a payload — prevents unauthorized actions.

---

### Error Taxonomy

| Category | Retryable | Use Case |
|---|---|---|
| `transient` | ✅ Yes | Timeout, service unavailable |
| `validation` | ❌ No | Invalid input, not found |
| `permission` | ❌ No | Account mismatch, unauthorized |
| `business` | ❌ No | Insufficient funds, policy violation |

---

## Verification Checklist

- [ ] Balance query returns correct balance (ACC-001 = $3200.00)
- [ ] Multi-concern query synthesizes all 3 tool results in single response
- [ ] Escalation hook returns ESC-XXXXXXXX reference, tool does NOT execute
- [ ] Transient error triggers retry (check logs for 2 attempts)
- [ ] Validation error does NOT retry (check logs for 1 attempt)
- [ ] All tests pass: `pytest tests/ -v`

---

## References

- **Exam Guide:** `docs/Claude_Certified_Architect_–_Foundations_Certification_Exam_Guide.pdf`
- **Design Doc:** `spec-docs/SDD.md`
- **Implementation Plan:** `spec-docs/PLAN.md`
- **Claude Agent SDK:** https://github.com/anthropics/anthropic-sdk-python
- **API Docs:** https://docs.anthropic.com/en/api/getting-started

---

## Notes

- The agent uses `claude-haiku-4-5-20251001` for cost efficiency
- Mock data is reset on each run (no persistent state)
- Escalation reference numbers are randomly generated (ESC-XXXXXXXX)
- The hook enforces business rules before tool execution (fail-safe)
