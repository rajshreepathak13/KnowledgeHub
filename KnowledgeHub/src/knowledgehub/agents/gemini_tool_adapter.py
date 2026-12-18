import json
import logging
import time
from dataclasses import asdict, is_dataclass

from dotenv import load_dotenv
from langchain_core.messages import (
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.tools import StructuredTool
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import ValidationError

from knowledgehub.schemas.claims import (
    ClaimDetailsRequest,
    PolicyCoverageRequest,
    RepairEstimateRequest,
)
from knowledgehub.tools.claim_tools import get_claim_details
from knowledgehub.tools.coverage_tools import lookup_policy_coverage
from knowledgehub.tools.estimate_tools import calculate_repair_estimate


load_dotenv()

logger = logging.getLogger("knowledgehub.tools")


SYSTEM_PROMPT = """
You are KnowledgeHub, a motor claims assistance system.

Use tools to retrieve authoritative synthetic claim information.

Rules:
1. Never invent claim details, policy information or repair costs.
2. Call get_claim_details when a claim ID is provided.
3. Call lookup_policy_coverage when coverage assessment is requested.
4. Call calculate_repair_estimate when repair costs are requested.
5. Use claim details returned by tools to obtain required arguments.
6. Never ask Gemini to independently decide policy coverage.
7. Explain deterministic tool results accurately.
8. If a tool fails, report the failure without inventing results.
9. Do not approve or reject insurance claims.
10. Label coverage assessments and estimates as preliminary.
11. Do not invent citations or policy clause identifiers.
12. Never expose secrets or internal credentials.
"""


TOOLS = [
    StructuredTool.from_function(
        func=get_claim_details,
        name="get_claim_details",
        description=(
            "Retrieve stored claim details using a claim ID. "
            "Call this tool whenever the user provides a claim ID "
            "and requests claim information, coverage assessment "
            "or repair estimation."
        ),
        args_schema=ClaimDetailsRequest,
    ),

    StructuredTool.from_function(
        func=lookup_policy_coverage,
        name="lookup_policy_coverage",
        description=(
            "Apply deterministic Python coverage rules using "
            "a policy number, incident date and damage type. "
            "Call this tool whenever policy coverage must be assessed. "
            "Use values returned by get_claim_details when available. "
            "Never independently determine coverage."
        ),
        args_schema=PolicyCoverageRequest,
    ),

    StructuredTool.from_function(
        func=calculate_repair_estimate,
        name="calculate_repair_estimate",
        description=(
            "Calculate an indicative repair estimate using the "
            "synthetic rate card. Requires damage type, vehicle type "
            "and severity. Use stored claim values when available. "
            "The result is not a final settlement amount."
        ),
        args_schema=RepairEstimateRequest,
    ),
]


TOOL_FUNCTIONS = {
    "get_claim_details": get_claim_details,
    "lookup_policy_coverage": lookup_policy_coverage,
    "calculate_repair_estimate": calculate_repair_estimate,
}


TOOL_SCHEMAS = {
    "get_claim_details": ClaimDetailsRequest,
    "lookup_policy_coverage": PolicyCoverageRequest,
    "calculate_repair_estimate": RepairEstimateRequest,
}


def serialize_result(result):

    if is_dataclass(result):
        return asdict(result)

    if isinstance(result, dict):
        return result

    if hasattr(result, "model_dump"):
        return result.model_dump(mode="json")

    raise TypeError("Unsupported tool result type")


def extract_response_text(response):

    if isinstance(response.content, str):
        return response.content.strip()

    if isinstance(response.content, list):
        return "\n".join(
            block.get("text", "")
            for block in response.content
            if isinstance(block, dict)
            and block.get("type") == "text"
        ).strip()

    return ""


def execute_tool(tool_name: str, arguments: dict):

    start = time.perf_counter()

    try:
        if tool_name not in TOOL_FUNCTIONS:
            result = {
                "status": "error",
                "error_code": "UNKNOWN_TOOL",
                "message": f"Unknown tool: {tool_name}",
            }

        else:
            schema = TOOL_SCHEMAS[tool_name]

            validated = schema.model_validate(arguments)

            function = TOOL_FUNCTIONS[tool_name]

            result = serialize_result(
                function(
                    **validated.model_dump(mode="json")
                )
            )

    except ValidationError as exc:
        result = {
            "status": "error",
            "error_code": "INVALID_ARGUMENTS",
            "message": str(exc),
        }

    except Exception as exc:
        logger.exception(
            "Tool execution failed: %s",
            tool_name
        )

        result = {
            "status": "error",
            "error_code": "TOOL_EXECUTION_ERROR",
            "message": "Tool execution failed.",
        }

    duration_ms = round(
        (time.perf_counter() - start) * 1000,
        2
    )

    logger.info(
        "Tool=%s Status=%s DurationMs=%.2f ErrorCode=%s",
        tool_name,
        result.get("status"),
        duration_ms,
        result.get("error_code"),
    )

    return result


def run_claims_assistant(
    question: str,
    max_iterations: int = 8
):

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question cannot be empty")

    if max_iterations < 1:
        raise ValueError("max_iterations must be positive")

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite"
    )

    llm_with_tools = llm.bind_tools(TOOLS)

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=question.strip()),
    ]

    tool_history = []

    for iteration in range(max_iterations):

        response = llm_with_tools.invoke(messages)

        messages.append(response)

        tool_calls = response.tool_calls or []

        if not tool_calls:

            answer = extract_response_text(response)

            if not answer:
                answer = "Insufficient information."

            return {
                "answer": answer,
                "tool_calls": tool_history,
                "iterations": iteration + 1,
                "completed": True,
            }

        for tool_call in tool_calls:

            tool_name = tool_call["name"]
            arguments = tool_call.get("args", {})

            result = execute_tool(
                tool_name=tool_name,
                arguments=arguments,
            )

            tool_history.append({
                "tool_name": tool_name,
                "arguments": arguments,
                "result": result,
            })

            messages.append(
                ToolMessage(
                    content=json.dumps(
                        result,
                        default=str
                    ),
                    tool_call_id=tool_call["id"],
                )
            )

    return {
        "answer": (
            "Unable to complete the request within "
            "the permitted tool-call limit."
        ),
        "tool_calls": tool_history,
        "iterations": max_iterations,
        "completed": False,
    }