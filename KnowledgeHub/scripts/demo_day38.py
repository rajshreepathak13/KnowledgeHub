import asyncio
import json

from knowledgehub.mcp.client import (
    create_mcp_client,
    discover_tools,
    invoke_tool,
)

from knowledgehub.mcp.research_workflow import (
    research_claim,
)

from knowledgehub.mcp.langgraph_adapter import (
    run_mcp_research_graph,
)


def display(title: str, data):

    print(f"\n{'=' * 60}")
    print(title)
    print("=" * 60)

    print(
        json.dumps(
            data,
            indent=2,
            default=str,
        )
    )


async def main():

    client = create_mcp_client()

    async with client:

        tools = await discover_tools(client)

        tool_names = {
            tool.name
            for tool in tools
        }

        required_tools = {
            "get_claim_details",
            "lookup_policy_coverage",
            "search_knowledge",
        }

        assert required_tools.issubset(tool_names)

        claim_result = await invoke_tool(
            client,
            "get_claim_details",
            {
                "claim_id": "CLM-1004"
            },
        )

        display(
            "CLAIM DETAILS",
            claim_result,
        )

        coverage_result = await invoke_tool(
            client,
            "lookup_policy_coverage",
            {
                "policy_number": "POLICY-5004",
                "incident_date": "2026-10-18",
                "damage_type": "front_bumper",
            },
        )

        display(
            "POLICY COVERAGE",
            coverage_result,
        )

        search_result = await invoke_tool(
            client,
            "search_knowledge",
            {
                "query": (
                    "documents required before "
                    "surveyor inspection"
                ),
                "source_types": ["sop"],
                "top_k": 5,
            },
        )

        display(
            "KNOWLEDGE SEARCH",
            search_result,
        )

        invalid_claim = await invoke_tool(
            client,
            "get_claim_details",
            {
                "claim_id": "CLM-9999"
            },
        )

        display(
            "UNKNOWN CLAIM",
            invalid_claim,
        )

        invalid_coverage = await invoke_tool(
            client,
            "lookup_policy_coverage",
            {
                "policy_number": "POLICY-5004",
                "incident_date": "invalid-date",
                "damage_type": "front_bumper",
            },
        )

        display(
            "INVALID COVERAGE ARGUMENTS",
            invalid_coverage,
        )

        research_result = await research_claim(
            claim_id="CLM-1004",
            client=client,
        )

        display(
            "BOUNDED EVIDENCE RESEARCH",
            research_result,
        )

        assert research_result["invocation_count"] <= 5

    graph_result = await run_mcp_research_graph(
        claim_id="CLM-1004"
    )

    display(
        "LANGGRAPH MCP INTEGRATION",
        graph_result,
    )


if __name__ == "__main__":
    asyncio.run(main())