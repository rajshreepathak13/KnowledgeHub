from dataclasses import dataclass


@dataclass(frozen=True)
class TimeoutConfig:

    gemini_generation: float = 60.0

    gemini_function_calling: float = 60.0

    embeddings: float = 45.0

    mcp_tool_call: float = 30.0

    database_operation: float = 15.0

    workflow_execution: float = 180.0


TIMEOUTS = TimeoutConfig()


def get_timeout(operation: str) -> float:

    timeout_mapping = {
        "gemini_generation": TIMEOUTS.gemini_generation,
        "gemini_function_calling": TIMEOUTS.gemini_function_calling,
        "embeddings": TIMEOUTS.embeddings,
        "mcp_tool_call": TIMEOUTS.mcp_tool_call,
        "database_operation": TIMEOUTS.database_operation,
        "workflow_execution": TIMEOUTS.workflow_execution,
    }

    if operation not in timeout_mapping:
        raise ValueError(
            f"Unknown timeout operation: {operation}"
        )

    return timeout_mapping[operation]