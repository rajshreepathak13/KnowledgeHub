import asyncio
import json
import os
import sys

from pathlib import Path

from dotenv import load_dotenv

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


PROJECT_ROOT = Path(__file__).resolve().parents[3]

SERVER_PATH = (
    PROJECT_ROOT
    / "src"
    / "knowledgehub"
    / "mcp"
    / "server.py"
)


def create_mcp_client():

    load_dotenv(
        PROJECT_ROOT / ".env"
    )

    environment = {
        "PYTHONPATH": str(
            PROJECT_ROOT / "src"
        ),
        "KNOWLEDGEHUB_MCP_ROLE": os.getenv(
            "KNOWLEDGEHUB_MCP_ROLE",
            "claims_officer"
        ),
    }

    for key in (
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
    ):
        value = os.getenv(key)

        if value:
            environment[key] = value

    transport = StdioTransport(
        command=sys.executable,
        args=[str(SERVER_PATH)],
        env=environment,
        cwd=str(PROJECT_ROOT),
    )

    return Client(transport)


async def discover_tools(client):

    tools = await client.list_tools()

    print("\nAVAILABLE MCP TOOLS")

    for tool in tools:

        print("\nName:", tool.name)

        print(
            "Description:",
            tool.description
        )

        print(
            "Input schema:",
            json.dumps(
                tool.inputSchema,
                indent=2,
                default=str
            )
        )

    return tools


async def invoke_tool(
    client,
    tool_name: str,
    arguments: dict,
):

    result = await client.call_tool(
        tool_name,
        arguments
    )

    if result.is_error:
        return {
            "ok": False,
            "error_code": "MCP_TOOL_ERROR",
            "message": str(result.content),
        }

    if result.data is not None:
        return result.data

    return {
        "ok": True,
        "content": [
            block.model_dump()
            for block in result.content
        ],
    }


async def main():

    client = create_mcp_client()

    async with client:

        await discover_tools(client)

        print("\nCLAIM LOOKUP")

        claim_result = await invoke_tool(
            client,
            "get_claim_details",
            {
                "claim_id": "CLM-1004"
            }
        )

        print(
            json.dumps(
                claim_result,
                indent=2,
                default=str
            )
        )

        print("\nKNOWLEDGE SEARCH")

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
            }
        )

        print(
            json.dumps(
                search_result,
                indent=2,
                default=str
            )
        )


if __name__ == "__main__":
    asyncio.run(main())