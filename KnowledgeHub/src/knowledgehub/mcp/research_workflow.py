import asyncio
import json
import time

from knowledgehub.mcp.client import (
    create_mcp_client,
    invoke_tool,
)


MAX_TOOL_CALLS = 5
MAX_PASSAGES = 5


class ResearchWorkflow:

    def __init__(self, client):
        self.client = client
        self.tool_calls = []
        self.invocation_count = 0

    async def call_tool(
        self,
        tool_name: str,
        arguments: dict,
    ) -> dict:

        if self.invocation_count >= MAX_TOOL_CALLS:
            return {
                "ok": False,
                "error_code": "TOOL_LIMIT_EXCEEDED",
                "message": "Maximum tool invocation limit reached.",
            }

        self.invocation_count += 1

        started = time.perf_counter()

        try:
            result = await invoke_tool(
                self.client,
                tool_name,
                arguments,
            )

        except Exception as exc:
            result = {
                "ok": False,
                "error_code": "MCP_EXECUTION_ERROR",
                "message": type(exc).__name__,
            }

        duration_ms = round(
            (time.perf_counter() - started) * 1000,
            2,
        )

        self.tool_calls.append({
            "tool_name": tool_name,
            "arguments": arguments,
            "status": (
                "success"
                if result.get("ok")
                else "error"
            ),
            "error_code": result.get("error_code"),
            "duration_ms": duration_ms,
        })

        return result


async def research_claim(
    claim_id: str,
    client,
) -> dict:

    if not isinstance(claim_id, str) or not claim_id.strip():
        raise ValueError("claim_id is required")

    workflow = ResearchWorkflow(client)

    claim_result = await workflow.call_tool(
        "get_claim_details",
        {
            "claim_id": claim_id.strip()
        },
    )

    if not claim_result.get("ok"):
        return {
            "claim_id": claim_id,
            "status": "error",
            "error": claim_result,
            "evidence_summary": [],
            "citations": [],
            "tool_calls": workflow.tool_calls,
            "invocation_count": workflow.invocation_count,
            "completed": False,
        }

    claim = claim_result.get("data") or {}

    required_fields = [
        "claim_id",
        "policy_number",
        "incident_date",
        "damage_type",
    ]

    missing_fields = [
        field
        for field in required_fields
        if not claim.get(field)
    ]

    if missing_fields:
        return {
            "claim_id": claim_id,
            "status": "error",
            "error": {
                "ok": False,
                "error_code": "INCOMPLETE_CLAIM_DATA",
                "missing_fields": missing_fields,
            },
            "evidence_summary": [],
            "citations": [],
            "tool_calls": workflow.tool_calls,
            "invocation_count": workflow.invocation_count,
            "completed": False,
        }

    query = (
        f"Motor claim {claim['damage_type']} "
        f"policy coverage exclusions and required "
        f"claim evidence before surveyor inspection"
    )

    search_result = await workflow.call_tool(
        "search_knowledge",
        {
            "query": query,
            "source_types": ["policy", "sop"],
            "top_k": MAX_PASSAGES,
        },
    )

    passages = []

    if search_result.get("ok"):
        passages = search_result.get(
            "results", []
        )[:MAX_PASSAGES]

    coverage_result = await workflow.call_tool(
        "lookup_policy_coverage",
        {
            "policy_number": claim["policy_number"],
            "incident_date": claim["incident_date"],
            "damage_type": claim["damage_type"],
        },
    )

    citations = []

    evidence_summary = []

    for passage in passages:

        document_id = passage.get("document_id")
        chunk_id = passage.get("chunk_id")

        if not document_id or not chunk_id:
            continue

        citation = {
            "document_id": document_id,
            "chunk_id": chunk_id,
            "page": passage.get("page"),
        }

        citations.append(citation)

        evidence_summary.append({
            "statement": passage.get("text", ""),
            "source": citation,
            "source_type": passage.get("source_type"),
        })

    policy_data = (
        coverage_result.get("data", {})
        if coverage_result.get("ok")
        else {}
    )

    status = (
        "completed"
        if search_result.get("ok")
        and coverage_result.get("ok")
        else "completed_with_errors"
    )

    return {
        "claim_id": claim_id,
        "status": status,
        "claim_details": claim,
        "policy_assessment": policy_data,
        "policy_assessment_source": {
            "tool": "lookup_policy_coverage",
            "rule_ids": policy_data.get(
                "deterministic_rule_ids", []
            ),
            "clause_ids": policy_data.get(
                "applicable_clause_ids", []
            ),
        },
        "evidence_summary": evidence_summary,
        "citations": citations,
        "missing_information": claim.get(
            "evidence_missing", []
        ),
        "uncertainty": (
            "Preliminary research only. "
            "All findings require human review."
        ),
        "tool_calls": workflow.tool_calls,
        "invocation_count": workflow.invocation_count,
        "completed": status == "completed",
    }


async def main():

    client = create_mcp_client()

    async with client:

        result = await research_claim(
            claim_id="CLM-1004",
            client=client,
        )

        print(
            json.dumps(
                result,
                indent=2,
                default=str,
            )
        )


if __name__ == "__main__":
    asyncio.run(main())