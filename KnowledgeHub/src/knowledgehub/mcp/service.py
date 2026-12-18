import os
from dataclasses import asdict, is_dataclass
from typing import Any

from pydantic import ValidationError

from knowledgehub.schemas.claims import (
    ClaimDetailsRequest,
    PolicyCoverageRequest,
)

from knowledgehub.tools.claim_tools import get_claim_details
from knowledgehub.tools.coverage_tools import lookup_policy_coverage

from knowledgehub.retrieval.dense_retriever import dense_retrieve

from knowledgehub.security.access_filters import (
    build_access_filter,
)


ALLOWED_SOURCE_TYPES = {
    "policy",
    "sop",
    "historical_claim",
}


def get_trusted_role() -> str:

    role = os.getenv("KNOWLEDGEHUB_MCP_ROLE")

    if role not in {
        "claims_officer",
        "claims_reviewer",
    }:
        raise PermissionError(
            "Missing or invalid MCP application role"
        )

    return role


def serialize_result(result: Any) -> dict:

    if is_dataclass(result):
        return asdict(result)

    if hasattr(result, "model_dump"):
        return result.model_dump(mode="json")

    if isinstance(result, dict):
        return result

    raise TypeError(
        "Unsupported service result type"
    )


def service_error(
    error_code: str,
    message: str,
) -> dict:

    return {
        "ok": False,
        "error_code": error_code,
        "message": message,
    }


def normalize_tool_result(result: Any) -> dict:

    data = serialize_result(result)

    if "ok" in data:
        return data

    status = data.get("status")

    if status == "success":
        return {
            "ok": True,
            "data": data.get("data"),
        }

    return {
        "ok": False,
        "error_code": data.get(
            "error_code",
            "TOOL_ERROR",
        ),
        "message": data.get(
            "message",
            "Tool execution failed",
        ),
    }


def mcp_get_claim_details(
    claim_id: str,
) -> dict:

    try:
        get_trusted_role()

        request = ClaimDetailsRequest(
            claim_id=claim_id
        )

        result = get_claim_details(
            request.claim_id
        )

        return normalize_tool_result(result)

    except PermissionError as exc:
        return service_error(
            "ACCESS_DENIED",
            str(exc),
        )

    except ValidationError:
        return service_error(
            "INVALID_ARGUMENTS",
            "Invalid claim ID",
        )

    except Exception:
        return service_error(
            "TOOL_EXECUTION_ERROR",
            "Claim lookup failed",
        )


def mcp_lookup_policy_coverage(
    policy_number: str,
    incident_date: str,
    damage_type: str,
) -> dict:

    try:
        get_trusted_role()

        request = PolicyCoverageRequest(
            policy_number=policy_number,
            incident_date=incident_date,
            damage_type=damage_type,
        )

        result = lookup_policy_coverage(
            policy_number=request.policy_number,
            incident_date=request.incident_date.isoformat(),
            damage_type=request.damage_type,
        )

        return normalize_tool_result(result)

    except PermissionError as exc:
        return service_error(
            "ACCESS_DENIED",
            str(exc),
        )

    except ValidationError:
        return service_error(
            "INVALID_ARGUMENTS",
            "Invalid policy coverage arguments",
        )

    except Exception:
        return service_error(
            "TOOL_EXECUTION_ERROR",
            "Policy coverage lookup failed",
        )


def mcp_search_knowledge(
    query: str,
    source_types: list[str] | None = None,
    top_k: int = 5,
) -> dict:

    try:
        role = get_trusted_role()

        if not isinstance(query, str) or not query.strip():
            return service_error(
                "INVALID_ARGUMENTS",
                "Query cannot be empty",
            )

        if not isinstance(top_k, int) or isinstance(top_k, bool):
            return service_error(
                "INVALID_ARGUMENTS",
                "top_k must be an integer",
            )

        if not 1 <= top_k <= 5:
            return service_error(
                "INVALID_ARGUMENTS",
                "top_k must be between 1 and 5",
            )

        if source_types is not None:

            if (
                not isinstance(source_types, list)
                or not source_types
                or any(
                    not isinstance(item, str)
                    or item not in ALLOWED_SOURCE_TYPES
                    for item in source_types
                )
            ):
                return service_error(
                    "INVALID_ARGUMENTS",
                    "Invalid source_types",
                )

        applied_filter = build_access_filter(
            role=role,
            source_types=source_types,
        )

        documents = dense_retrieve(
            question=query.strip(),
            top_k=top_k,
            source_types=source_types,
            role=role,
        )

        results = []

        for doc in documents:

            metadata = doc.metadata

            results.append({
                "document_id": metadata.get("document_id"),
                "chunk_id": metadata.get("chunk_id"),
                "source_type": metadata.get("source_type"),
                "page": metadata.get(
                    "page_label",
                    metadata.get("page"),
                ),
                "text": doc.page_content,
            })

        return {
            "ok": True,
            "query": query.strip(),
            "results": results,
            "total_results": len(results),
            "applied_filters": applied_filter,
            "citations": [
                {
                    "document_id": item["document_id"],
                    "chunk_id": item["chunk_id"],
                    "page": item["page"],
                }
                for item in results
            ],
        }

    except PermissionError as exc:
        return service_error(
            "ACCESS_DENIED",
            str(exc),
        )

    except Exception:
        return service_error(
            "TOOL_EXECUTION_ERROR",
            "Knowledge retrieval failed",
        )