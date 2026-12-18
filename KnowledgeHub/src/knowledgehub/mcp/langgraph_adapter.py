from typing import Any, TypedDict

from langgraph.graph import StateGraph, START, END

from knowledgehub.mcp.client import create_mcp_client
from knowledgehub.mcp.research_workflow import research_claim


class MCPResearchState(TypedDict, total=False):
    claim_id: str
    research_result: dict[str, Any]
    status: str
    errors: list[str]


async def mcp_research_node(
    state: MCPResearchState,
) -> dict:

    claim_id = state.get("claim_id")

    if not claim_id:
        return {
            "status": "error",
            "errors": ["CLAIM_ID_REQUIRED"],
            "research_result": {},
        }

    client = create_mcp_client()

    try:
        async with client:

            result = await research_claim(
                claim_id=claim_id,
                client=client,
            )

        if result.get("completed"):
            errors = []

        else:
            error = result.get("error") or {}

            errors = [
                error.get(
                    "error_code",
                    "RESEARCH_INCOMPLETE",
                )
            ]

        return {
            "research_result": result,
            "status": result.get("status", "error"),
            "errors": errors,
        }

    except Exception as exc:

        return {
            "research_result": {},
            "status": "error",
            "errors": [
                f"MCP_RESEARCH_ERROR: {type(exc).__name__}"
            ],
        }


def build_mcp_research_graph():

    workflow = StateGraph(MCPResearchState)

    workflow.add_node(
        "mcp_research",
        mcp_research_node,
    )

    workflow.add_edge(
        START,
        "mcp_research",
    )

    workflow.add_edge(
        "mcp_research",
        END,
    )

    return workflow.compile()


async def run_mcp_research_graph(
    claim_id: str,
) -> dict:

    if not isinstance(claim_id, str) or not claim_id.strip():
        raise ValueError("claim_id is required")

    graph = build_mcp_research_graph()

    initial_state: MCPResearchState = {
        "claim_id": claim_id.strip(),
        "research_result": {},
        "status": "pending",
        "errors": [],
    }

    return await graph.ainvoke(
        initial_state,
        config={
            "recursion_limit": 5,
        },
    )