from fastmcp import FastMCP

from knowledgehub.mcp.service import (
    mcp_get_claim_details,
    mcp_lookup_policy_coverage,
    mcp_search_knowledge,
)


mcp = FastMCP(
    "KnowledgeHub MCP Server"
)


@mcp.tool
def get_claim_details(
    claim_id: str,
) -> dict:
    """
    Retrieve authoritative synthetic claim details.

    Use this tool when a claim ID is provided and the
    assistant needs claim status, policy number, incident
    date, damage type, vehicle type, severity, or evidence.

    Unknown claims return CLAIM_NOT_FOUND.
    """

    return mcp_get_claim_details(
        claim_id=claim_id
    )


@mcp.tool
def lookup_policy_coverage(
    policy_number: str,
    incident_date: str,
    damage_type: str,
) -> dict:
    """
    Apply deterministic motor insurance coverage rules.

    Use this tool when the assistant needs to assess
    whether a policy was active on the incident date
    and identify applicable coverage rules or exclusions.

    Coverage is calculated by existing Python business
    logic, not by the language model.

    Results are preliminary and require human review.
    """

    return mcp_lookup_policy_coverage(
        policy_number=policy_number,
        incident_date=incident_date,
        damage_type=damage_type,
    )


@mcp.tool
def search_knowledge(
    query: str,
    source_types: list[str] | None = None,
    top_k: int = 5,
) -> dict:
    """
    Search authorized KnowledgeHub policy, SOP, and
    historical claim passages.

    Use this tool when supporting documentary evidence
    or citations are required.

    Role-based access restrictions are applied before
    retrieving document content.

    Returns up to five passages with document IDs,
    chunk IDs, page references, and source types.
    """

    return mcp_search_knowledge(
        query=query,
        source_types=source_types,
        top_k=top_k,
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")