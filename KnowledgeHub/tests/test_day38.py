from unittest.mock import AsyncMock, patch

import pytest
from fastmcp import Client

from knowledgehub.mcp.server import mcp

from knowledgehub.mcp.service import (
    mcp_get_claim_details,
    mcp_lookup_policy_coverage,
    mcp_search_knowledge,
)

from knowledgehub.mcp.research_workflow import (
    ResearchWorkflow,
    research_claim,
)

from knowledgehub.mcp.langgraph_adapter import (
    mcp_research_node,
    build_mcp_research_graph,
    run_mcp_research_graph,
)


@pytest.fixture
def authorized_role(monkeypatch):

    monkeypatch.setenv(
        "KNOWLEDGEHUB_MCP_ROLE",
        "claims_officer",
    )


def test_claim_lookup(authorized_role):

    result = mcp_get_claim_details(
        "CLM-1004"
    )

    assert result["ok"] is True

    assert (
        result["data"]["claim_id"]
        == "CLM-1004"
    )


def test_unknown_claim(authorized_role):

    result = mcp_get_claim_details(
        "CLM-9999"
    )

    assert result["ok"] is False

    assert (
        result["error_code"]
        == "CLAIM_NOT_FOUND"
    )


def test_policy_coverage(authorized_role):

    result = mcp_lookup_policy_coverage(
        policy_number="POLICY-5004",
        incident_date="2026-10-18",
        damage_type="front_bumper",
    )

    assert result["ok"] is True

    assert (
        result["data"]["coverage_result"]
        == "needs_review"
    )


def test_invalid_date(authorized_role):

    result = mcp_lookup_policy_coverage(
        policy_number="POLICY-5004",
        incident_date="invalid-date",
        damage_type="front_bumper",
    )

    assert result["ok"] is False

    assert (
        result["error_code"]
        == "INVALID_ARGUMENTS"
    )


def test_missing_role(monkeypatch):

    monkeypatch.delenv(
        "KNOWLEDGEHUB_MCP_ROLE",
        raising=False,
    )

    result = mcp_get_claim_details(
        "CLM-1004"
    )

    assert result["ok"] is False

    assert result["error_code"] == "ACCESS_DENIED"


def test_unknown_role(monkeypatch):

    monkeypatch.setenv(
        "KNOWLEDGEHUB_MCP_ROLE",
        "unknown",
    )

    result = mcp_get_claim_details(
        "CLM-1004"
    )

    assert result["ok"] is False

    assert result["error_code"] == "ACCESS_DENIED"


def test_empty_search(authorized_role):

    result = mcp_search_knowledge(
        query="",
        top_k=5,
    )

    assert result["ok"] is False

    assert (
        result["error_code"]
        == "INVALID_ARGUMENTS"
    )


def test_invalid_top_k(authorized_role):

    result = mcp_search_knowledge(
        query="surveyor inspection",
        top_k=10,
    )

    assert result["ok"] is False

    assert (
        result["error_code"]
        == "INVALID_ARGUMENTS"
    )


def test_invalid_source_type(authorized_role):

    result = mcp_search_knowledge(
        query="motor policy",
        source_types=["restricted_unknown"],
        top_k=5,
    )

    assert result["ok"] is False

    assert (
        result["error_code"]
        == "INVALID_ARGUMENTS"
    )


@patch(
    "knowledgehub.mcp.service.dense_retrieve"
)
def test_authorized_search(
    mock_retrieve,
    authorized_role,
):

    mock_retrieve.return_value = []

    result = mcp_search_knowledge(
        query="surveyor inspection",
        source_types=["sop"],
        top_k=5,
    )

    assert result["ok"] is True

    assert result["total_results"] == 0

    mock_retrieve.assert_called_once_with(
        question="surveyor inspection",
        top_k=5,
        source_types=["sop"],
        role="claims_officer",
    )


@pytest.mark.asyncio
async def test_mcp_tool_discovery():

    async with Client(mcp) as client:

        tools = await client.list_tools()

        names = {
            tool.name
            for tool in tools
        }

        assert {
            "get_claim_details",
            "lookup_policy_coverage",
            "search_knowledge",
        }.issubset(names)

        for tool in tools:
            assert tool.description
            assert tool.inputSchema


@pytest.mark.asyncio
async def test_mcp_claim_invocation(
    authorized_role,
):

    async with Client(mcp) as client:

        result = await client.call_tool(
            "get_claim_details",
            {
                "claim_id": "CLM-1004"
            },
        )

        assert result.is_error is False

        assert result.data["ok"] is True


@pytest.mark.asyncio
async def test_mcp_unknown_claim(
    authorized_role,
):

    async with Client(mcp) as client:

        result = await client.call_tool(
            "get_claim_details",
            {
                "claim_id": "CLM-9999"
            },
        )

        assert result.data["ok"] is False

        assert (
            result.data["error_code"]
            == "CLAIM_NOT_FOUND"
        )


@pytest.mark.asyncio
async def test_research_tool_limit():

    workflow = ResearchWorkflow(
        client=object()
    )

    workflow.invocation_count = 5

    result = await workflow.call_tool(
        "get_claim_details",
        {
            "claim_id": "CLM-1004"
        },
    )

    assert result["ok"] is False

    assert (
        result["error_code"]
        == "TOOL_LIMIT_EXCEEDED"
    )

    assert workflow.invocation_count == 5


@pytest.mark.asyncio
async def test_research_unknown_claim():

    with patch(
        "knowledgehub.mcp.research_workflow.invoke_tool",
        new_callable=AsyncMock,
    ) as mock_tool:

        mock_tool.return_value = {
            "ok": False,
            "error_code": "CLAIM_NOT_FOUND",
        }

        result = await research_claim(
            claim_id="CLM-9999",
            client=object(),
        )

    assert result["completed"] is False

    assert result["invocation_count"] == 1

    assert (
        result["error"]["error_code"]
        == "CLAIM_NOT_FOUND"
    )


@pytest.mark.asyncio
async def test_bounded_research():

    claim = {
        "claim_id": "CLM-1004",
        "policy_number": "POLICY-5004",
        "incident_date": "2026-10-18",
        "damage_type": "front_bumper",
        "evidence_missing": [],
    }

    tool_results = [
        {
            "ok": True,
            "data": claim,
        },
        {
            "ok": True,
            "results": [
                {
                    "document_id": "POL-001",
                    "chunk_id": "POL-001-chunk-0",
                    "page": 1,
                    "source_type": "policy",
                    "text": "Synthetic policy evidence",
                }
            ],
        },
        {
            "ok": True,
            "data": {
                "coverage_result": "needs_review",
                "deterministic_rule_ids": ["OD-ACC-001"],
                "applicable_clause_ids": ["POL-001"],
            },
        },
    ]

    with patch(
        "knowledgehub.mcp.research_workflow.invoke_tool",
        new_callable=AsyncMock,
    ) as mock_tool:

        mock_tool.side_effect = tool_results

        result = await research_claim(
            claim_id="CLM-1004",
            client=object(),
        )

    assert result["completed"] is True

    assert result["invocation_count"] == 3

    assert result["invocation_count"] <= 5

    assert len(result["citations"]) == 1

    assert (
        result["citations"][0]["document_id"]
        == "POL-001"
    )


def test_langgraph_compilation():

    graph = build_mcp_research_graph()

    assert graph is not None


@pytest.mark.asyncio
async def test_langgraph_missing_claim_id():

    result = await mcp_research_node(
        {}
    )

    assert result["status"] == "error"

    assert "CLAIM_ID_REQUIRED" in result["errors"]


@pytest.mark.asyncio
async def test_langgraph_integration():

    mock_result = {
        "claim_id": "CLM-1004",
        "status": "completed",
        "completed": True,
        "invocation_count": 3,
        "citations": [],
    }

    with patch(
        "knowledgehub.mcp.langgraph_adapter.create_mcp_client"
    ) as mock_client:

        with patch(
            "knowledgehub.mcp.langgraph_adapter.research_claim",
            new_callable=AsyncMock,
        ) as mock_research:

            mock_research.return_value = mock_result

            result = await run_mcp_research_graph(
                "CLM-1004"
            )

    assert result["status"] == "completed"

    assert result["research_result"]["completed"] is True

    assert result["errors"] == []