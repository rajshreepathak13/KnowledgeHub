from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolResult:
    tool_name: str
    status: str
    data: Any = None
    error_code: str | None = None
    message: str | None = None
    metadata: dict = field(default_factory=dict)


def tool_success(
    tool_name: str,
    data: Any,
    metadata: dict | None = None
) -> ToolResult:

    return ToolResult(
        tool_name=tool_name,
        status="success",
        data=data,
        metadata=metadata or {}
    )


def tool_failure(
    tool_name: str,
    error_code: str,
    message: str
) -> ToolResult:

    return ToolResult(
        tool_name=tool_name,
        status="error",
        error_code=error_code,
        message=message
    )