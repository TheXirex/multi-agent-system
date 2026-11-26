from collections.abc import Callable, Iterator, Set
import logging
from typing import Any, Optional

from shared.llm.constants import TRANSIENT_HTTP_STATUS_CODES

logger = logging.getLogger(__name__)


def extract_text_from_message_content(content: Any) -> str:
    """Extracts plain text string from LangChain message content (str or list of text blocks)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict) and "text" in part:
                parts.append(str(part["text"]))
            elif isinstance(part, str):
                parts.append(part)
            elif hasattr(part, "text"):
                parts.append(str(part.text))
            else:
                parts.append(str(part))
        return "".join(parts)
    return str(content)


def iter_exception_chain(exc: BaseException) -> Iterator[BaseException]:
    """Yields each unique exception along the __cause__ / __context__ chain."""
    current: Optional[BaseException] = exc
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        yield current
        current = current.__cause__ or current.__context__


def extract_http_status_code(exc: BaseException) -> Optional[int]:
    """Walks the exception chain to extract an integer HTTP status code from provider SDK errors."""
    for current in iter_exception_chain(exc):
        status_code = getattr(current, "code", None)
        if not isinstance(status_code, int):
            status_code = getattr(current, "status_code", None)
        if isinstance(status_code, int):
            return status_code
    return None


def is_transient_provider_error(
    exc: BaseException,
    status_codes: Set[int] = TRANSIENT_HTTP_STATUS_CODES,
) -> bool:
    """Returns True if the exception chain carries one of the transient HTTP status codes."""
    return extract_http_status_code(exc) in status_codes


def invoke_with_fallback(
    model: Any,
    input: Any,
    *,
    model_name: str,
    fallback: Optional[Any] = None,
    fallback_name: Optional[str] = None,
    should_fallback: Callable[[BaseException], bool] = is_transient_provider_error,
    config: Optional[Any] = None,
    **kwargs: Any,
) -> Any:
    """Synchronously invokes a runnable, falling back on transient provider errors if configured."""
    try:
        return model.invoke(input, config=config, **kwargs)
    except Exception as exc:
        if fallback is not None and should_fallback(exc):
            logger.warning(
                "Model '%s' failed with HTTP %s. Falling back to '%s'.",
                model_name,
                extract_http_status_code(exc),
                fallback_name,
            )
            return fallback.invoke(input, config=config, **kwargs)
        raise


async def ainvoke_with_fallback(
    model: Any,
    input: Any,
    *,
    model_name: str,
    fallback: Optional[Any] = None,
    fallback_name: Optional[str] = None,
    should_fallback: Callable[[BaseException], bool] = is_transient_provider_error,
    config: Optional[Any] = None,
    **kwargs: Any,
) -> Any:
    """Asynchronously invokes a runnable, falling back on transient provider errors if configured."""
    try:
        return await model.ainvoke(input, config=config, **kwargs)
    except Exception as exc:
        if fallback is not None and should_fallback(exc):
            logger.warning(
                "Model '%s' failed with HTTP %s. Falling back to '%s'.",
                model_name,
                extract_http_status_code(exc),
                fallback_name,
            )
            return await fallback.ainvoke(input, config=config, **kwargs)
        raise
