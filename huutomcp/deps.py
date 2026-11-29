import inspect
from functools import wraps
from typing import Any, Callable, Literal
from zoneinfo import ZoneInfo

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from logger import logger
from mcp_utils import get_doc, get_literal
from huutomcp.auth import public_tool_auth, admin_tool_auth

__all__ = [
    "HELSINKI",
    "UTC",
    "MediaFormat",
    "Condition",
    "Status",
    "get_doc",
    "get_literal",
    "public_tool_auth",
    "admin_tool_auth",
    "log_toolcall",
]

HELSINKI = ZoneInfo("Europe/Helsinki")
UTC = ZoneInfo("UTC")

MediaFormat = Literal[*get_literal(literal_name="media_format")]  # type: ignore
Condition = Literal[*get_literal(literal_name="condition")]  # type: ignore
Status = Literal[*get_literal(literal_name="status")]  # type: ignore


def _format_arguments(kwargs: dict[str, Any]) -> str:
    return ", ".join(
        f"{key}={value}"
        for key, value in kwargs.items()
        if not isinstance(value, (Redis, AsyncSession))
    )


def log_toolcall(fn: Callable[..., Any]) -> Callable[..., Any]:
    def _log(kwargs: dict[str, Any]) -> None:
        logger.info(f"Tool call: name={fn.__qualname__}, arguments={_format_arguments(kwargs)}")

    if inspect.iscoroutinefunction(fn):

        @wraps(fn)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            _log(kwargs)
            return await fn(*args, **kwargs)

        return async_wrapper

    @wraps(fn)
    def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
        _log(kwargs)
        return fn(*args, **kwargs)

    return sync_wrapper
