# Plan: Add Execution Logging with Rich

## Context

The agent runs silently — zero logs exist outside of `src/main.py`. During a full execution, the user cannot see which tools were called, what inputs/outputs they received, whether escalation triggered, or how many retry attempts happened. This plan adds structured, colored logging throughout the execution pipeline using Python's `logging` module + `rich`.

---

## Approach

Use `logging` + `rich.logging.RichHandler` for colored terminal output. Level controlled via `LOG_LEVEL` env var (default: `INFO`). One shared logger per module via `logging.getLogger(__name__)`.

### Step 1 — Add `rich` dependency

Add `rich` to `requirements.txt`.

### Step 2 — Create `src/utils/logger.py`

New file with a `setup_logging()` function that configures the root logger with `RichHandler`. Called once from `src/main.py` before `run_agent()`.

```python
# src/utils/logger.py
import logging
import os
from rich.logging import RichHandler

def setup_logging():
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(
        level=level,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(rich_tracebacks=True, markup=True)]
    )
```

### Step 3 — Add logs to `src/agent/loop.py`

Key insertion points:

| Event | Level | Message example |
|---|---|---|
| Loop iteration start | DEBUG | `[Iteration 1] Calling API with 2 messages` |
| API response received | DEBUG | `stop_reason=tool_use` |
| Tool call identified | INFO | `→ Calling tool: get_account_balance {"account_id": "ACC-001"}` |
| Hook intercepted (escalation) | WARNING | `⚠ Escalation triggered for process_transfer — ref ESC-XXXXXXXX` |
| Tool executed successfully | INFO | `✓ Tool result: {"balance": 1500.0, ...}` |
| Tool returned error | WARNING | `✗ Tool error [category]: description` |
| Loop max iterations hit | WARNING | `Loop exceeded max iterations (10)` |
| Loop end_turn | INFO | `Agent response ready` |

### Step 4 — Add logs to `src/agent/error_handler.py`

| Event | Level | Message example |
|---|---|---|
| Retry attempt | WARNING | `Retrying (attempt 1/2) after transient error — sleeping 1s` |
| Max retries exhausted | ERROR | `Max retries reached for tool — returning error` |

### Step 5 — Add logs to `src/hooks/business_rules.py`

| Event | Level | Message example |
|---|---|---|
| Hook evaluating tool | DEBUG | `Pre-tool hook: checking process_transfer amount=750.0` |
| Escalation decision | WARNING | `Escalation: amount 750.0 > threshold 500.0 — ref ESC-XXXXXXXX` |
| Hook allows tool | DEBUG | `Pre-tool hook: allowing process_transfer` |

---

## Files to Modify

- `requirements.txt` — add `rich`
- `src/main.py` — call `setup_logging()` before `run_agent()`
- **New:** `src/utils/__init__.py` (empty)
- **New:** `src/utils/logger.py` — `setup_logging()` function
- `src/agent/loop.py` — add `logger = logging.getLogger(__name__)` + log calls
- `src/agent/error_handler.py` — add logger + retry logs
- `src/hooks/business_rules.py` — add logger + escalation logs

---

## Verification

```bash
# Run from project root with venv active:
python -m src.main "What is the balance of account ACC-001?"

# Expected: colored rich logs showing iteration, tool call, and result
# To see debug-level detail:
LOG_LEVEL=DEBUG python -m src.main "Transfer 600 from ACC-001 to ACC-002"
# Expected: escalation warning log visible
```
