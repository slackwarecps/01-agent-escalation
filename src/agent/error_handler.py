import logging
import time
from typing import Any

logger = logging.getLogger(__name__)


def make_error(
    category: str,
    description: str,
    retryable: bool,
    **extra: Any
) -> dict[str, Any]:
    """Factory for structured error responses.

    Args:
        category: One of 'transient', 'validation', 'permission', 'business'
        description: Human-readable explanation
        retryable: Whether the agent should retry this operation
        **extra: Additional fields (e.g., 'escalated': True)

    Returns:
        Error payload dict with isError=True
    """
    return {
        "isError": True,
        "errorCategory": category,
        "isRetryable": retryable,
        "description": description,
        **extra
    }


# Pre-defined error constants
TRANSIENT_ERROR = make_error(
    "transient",
    "Service temporarily unavailable. Please retry.",
    True
)

VALIDATION_ERROR_TEMPLATE = "Validation failed: {detail}"

def validation_error(detail: str) -> dict[str, Any]:
    return make_error("validation", VALIDATION_ERROR_TEMPLATE.format(detail=detail), False)

PERMISSION_ERROR_TEMPLATE = "Permission denied: {detail}"

def permission_error(detail: str) -> dict[str, Any]:
    return make_error("permission", PERMISSION_ERROR_TEMPLATE.format(detail=detail), False)

BUSINESS_ERROR_TEMPLATE = "Business rule violation: {detail}"

def business_error(detail: str, **extra: Any) -> dict[str, Any]:
    return make_error("business", BUSINESS_ERROR_TEMPLATE.format(detail=detail), False, **extra)


def retry_with_backoff(func, *args, max_retries: int = 2, **kwargs) -> Any:
    """Execute function with exponential backoff retry on transient errors.

    Args:
        func: Callable that returns a result dict with optional isError/isRetryable
        max_retries: Number of retry attempts (default 2)
        *args, **kwargs: Arguments to pass to func

    Returns:
        Final result dict
    """
    for attempt in range(max_retries + 1):
        result = func(*args, **kwargs)

        if not result.get("isError"):
            return result

        if not result.get("isRetryable") or attempt >= max_retries:
            if attempt > 0:
                logger.error("Max retries reached — returning error")
            return result

        sleep_time = 2 ** attempt
        logger.warning(
            f"Retrying (attempt {attempt + 1}/{max_retries}) "
            f"after transient error — sleeping {sleep_time}s"
        )
        time.sleep(sleep_time)

    return result
