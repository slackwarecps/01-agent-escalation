# SDD — Exercise 01: Multi-Tool Agent with Escalation Logic
**Certification:** Claude Certified Architect – Foundations  
**Domain:** 1 (Agentic Architecture), 2 (Tool Design & MCP), 5 (Context Management & Reliability)

---

## 1. Context

This exercise implements a banking assistant agent to practice the five key agentic patterns the exam tests:
- Correct `stop_reason` loop termination
- Tool boundary design that prevents selection confusion
- Structured error taxonomy with retry semantics
- Programmatic business-rule hooks (pre-tool interception)
- Multi-concern request decomposition and synthesis

Domain chosen: **Financial Services** — naturally surfaces threshold-based escalation (transfers > $500), permission errors, and multi-concern queries ("check my balance and process a refund").

---

## 2. Tech Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11+ |
| LLM Client | `anthropic` SDK (pip) |
| Tool protocol | Claude native tool_use (not MCP server — keeps exercise self-contained) |
| Test runner | `pytest` |

---

## 3. Project Structure

```
01-agent-escalation/
├── src/
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── account.py          # get_account_balance, get_account_statement
│   │   ├── transactions.py     # process_transfer, request_refund
│   │   └── registry.py         # Tool schemas + dispatcher
│   ├── hooks/
│   │   └── business_rules.py   # Pre-tool interceptor
│   ├── agent/
│   │   ├── loop.py             # Agentic loop (stop_reason controller)
│   │   └── error_handler.py    # Error taxonomy + retry logic
│   └── main.py                 # CLI entry point
├── tests/
│   ├── test_tools.py
│   ├── test_loop.py
│   └── test_escalation.py
├── requirements.txt
└── README.md
```

---

## 4. Tool Definitions (Step 1)

### Why These 4 Tools

`get_account_balance` and `get_account_statement` are intentionally similar — both read account data. The descriptions must be precise enough that Claude never confuses them. Similarly `process_transfer` and `request_refund` both move money but have inverse semantics.

### Tool 1: `get_account_balance`
```python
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
            "account_id": {"type": "string", "description": "Account identifier, e.g. 'ACC-001'"}
        },
        "required": ["account_id"]
    }
}
```

### Tool 2: `get_account_statement`
```python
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
            "account_id": {"type": "string"},
            "days": {"type": "integer", "description": "Number of past days to retrieve (1-90)", "default": 30}
        },
        "required": ["account_id"]
    }
}
```

### Tool 3: `process_transfer`
```python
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
            "from_account": {"type": "string"},
            "to_account":   {"type": "string"},
            "amount":       {"type": "number", "description": "Amount in USD, must be > 0"},
            "description":  {"type": "string", "description": "Payment memo"}
        },
        "required": ["from_account", "to_account", "amount"]
    }
}
```

### Tool 4: `request_refund`
```python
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
            "transaction_id": {"type": "string", "description": "ID of the transaction to refund"},
            "amount":         {"type": "number", "description": "Refund amount in USD"},
            "reason":         {"type": "string", "description": "Reason for the refund request"}
        },
        "required": ["transaction_id", "amount", "reason"]
    }
}
```

---

## 5. Agentic Loop (Step 2)

### File: `src/agent/loop.py`

```python
def run_agent(user_message: str) -> str:
    messages = [{"role": "user", "content": user_message}]

    while True:
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=4096,
            tools=TOOL_SCHEMAS,
            messages=messages,
        )

        # Step 2: Check stop_reason — the ONLY correct termination signal
        if response.stop_reason == "end_turn":
            return _extract_text(response)

        elif response.stop_reason == "tool_use":
            # Append assistant turn (includes tool_use blocks)
            messages.append({"role": "assistant", "content": response.content})

            # Execute all requested tools and collect results
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = execute_tool(block.name, block.input)  # hooks fire here
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result),
                        "is_error": result.get("isError", False),
                    })

            messages.append({"role": "user", "content": tool_results})
            # Loop continues — Claude will process results and decide next step

        else:
            # max_tokens, stop_sequence, etc.
            return f"[Loop stopped unexpectedly: stop_reason={response.stop_reason}]"
```

**Key invariant:** `stop_reason` is the ONLY termination condition. No iteration counters, no text parsing.

---

## 6. Structured Error Responses (Step 3)

### Error Taxonomy

| `errorCategory` | `isRetryable` | Agent Behavior |
|---|---|---|
| `transient` | `true` | Retry up to 2 times with backoff |
| `validation` | `false` | Explain input problem to user |
| `permission` | `false` | Explain policy, offer escalation |
| `business` | `false` | Explain business rule (e.g., limit) |

### File: `src/agent/error_handler.py`

```python
def make_error(category: str, description: str, retryable: bool, **extra) -> dict:
    return {
        "isError": True,
        "errorCategory": category,     # transient | validation | permission | business
        "isRetryable": retryable,
        "description": description,
        **extra
    }

# Examples produced by tool implementations:
TRANSIENT = make_error("transient", "Service temporarily unavailable. Please retry.", True)
VALIDATION = make_error("validation", "account_id 'XYZ' not found. Verify the account number.", False)
PERMISSION = make_error("permission", "Account ACC-002 does not belong to this session.", False)
```

### Error handling in loop
```python
# In execute_tool, after getting result:
if result.get("isError") and result.get("isRetryable"):
    # Retry once with exponential backoff
    time.sleep(1)
    result = execute_tool(tool_name, tool_input)
```

---

## 7. Business-Rule Hook / Escalation (Step 4)

### File: `src/hooks/business_rules.py`

This hook intercepts tool calls BEFORE execution. When triggered, it returns an escalation payload instead of executing the tool.

```python
ESCALATION_THRESHOLD = 500.00  # USD

def pre_tool_hook(tool_name: str, tool_input: dict) -> dict | None:
    """
    Returns an error payload to short-circuit tool execution,
    or None to allow the tool to proceed normally.
    """
    if tool_name in ("process_transfer", "request_refund"):
        amount = tool_input.get("amount", 0)
        if amount > ESCALATION_THRESHOLD:
            return {
                "isError": True,
                "errorCategory": "business",
                "isRetryable": False,
                "escalated": True,
                "description": (
                    f"This operation (${amount:.2f}) exceeds the ${ESCALATION_THRESHOLD:.2f} "
                    f"automated authorization limit. The request has been escalated to a "
                    f"human agent. Reference number: ESC-{uuid4().hex[:8].upper()}. "
                    f"A specialist will contact you within 2 business hours."
                ),
            }
    return None  # No interception — proceed normally
```

### Integration point in loop
```python
def execute_tool(name: str, input: dict) -> dict:
    # Hook fires first
    intercepted = pre_tool_hook(name, input)
    if intercepted:
        return intercepted
    # Normal dispatch
    return TOOL_REGISTRY[name](input)
```

---

## 8. Multi-Concern Message Test (Step 5)

### Test scenario
```
User: "I need to check my balance, see my last 5 transactions, and refund transaction TXN-9921 for $75 because it was charged twice."
```

Expected agent behavior:
1. Claude decomposes into 3 tool calls (may be sequential or parallel within one turn)
2. `get_account_balance("ACC-001")` → balance result
3. `get_account_statement("ACC-001", days=30)` → transaction list
4. `request_refund("TXN-9921", 75.00, "duplicate charge")` → refund confirmation
5. Single synthesized response covers all three concerns

### Escalation test scenario
```
User: "Transfer $1,200 to account ACC-002"
```
Expected: Hook fires, escalation payload returned, Claude explains the escalation reference number.

---

## 9. Mock Data

Tools will use in-memory mock data (no external DB needed for this exercise):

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
        {"id": "TXN-9921", "date": "2026-06-25", "amount": -75.00, "desc": "Streaming Duplicate"},
    ]
}
```

---

## 10. Implementation Order

| Step | File | What to build |
|---|---|---|
| 1 | `requirements.txt` | `anthropic`, `python-dotenv`, `pytest` |
| 2 | `src/tools/account.py` | `get_account_balance`, `get_account_statement` implementations |
| 3 | `src/tools/transactions.py` | `process_transfer`, `request_refund` implementations |
| 4 | `src/tools/registry.py` | Tool schema list + name→function dispatcher |
| 5 | `src/agent/error_handler.py` | `make_error()` factory + retry helper |
| 6 | `src/hooks/business_rules.py` | `pre_tool_hook()` interceptor |
| 7 | `src/agent/loop.py` | Main agentic loop with `stop_reason` controller |
| 8 | `src/main.py` | CLI: read user input, call `run_agent()`, print response |
| 9 | `tests/` | pytest for each domain concern |
| 10 | `README.md` | Setup instructions + exercise mapping |

---

## 11. Verification Plan

```bash
# 1. Install deps
pip install -r requirements.txt

# 2. Set API key
export ANTHROPIC_API_KEY=sk-ant-...

# 3. Run single balance query
python src/main.py "What is the balance of account ACC-001?"

# 4. Run multi-concern query
python src/main.py "Check my balance, show last 10 transactions, and refund TXN-9921 for $75 — it was duplicated."

# 5. Trigger escalation hook
python src/main.py "Please transfer $1,200 from ACC-001 to ACC-002"

# 6. Trigger transient error (mock by passing special account id)
python src/main.py "Check balance for account ACC-TIMEOUT"

# 7. Run all tests
pytest tests/ -v
```

**Success criteria:**
- Balance query: `stop_reason == "end_turn"` on second turn (1 tool call cycle)
- Multi-concern: single synthesis paragraph covering all 3 answers
- Escalation: response includes ESC-XXXXXXXX reference number, no tool execution occurred
- Transient error: agent retries once, then explains unavailability
- Validation error: agent explains what input was wrong, does not retry
