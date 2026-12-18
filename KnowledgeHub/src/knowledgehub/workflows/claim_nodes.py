import time
from typing import Any
from uuid import uuid4

from knowledgehub.tools.claim_tools import get_claim_details
from knowledgehub.tools.coverage_tools import lookup_policy_coverage
from knowledgehub.tools.estimate_tools import calculate_repair_estimate
from knowledgehub.retrieval.dense_retriever import dense_retrieve
from knowledgehub.security.access_filters import build_access_filter
from knowledgehub.workflows.claim_state import ClaimAssessmentState


def _record_event(
    state: ClaimAssessmentState,
    node: str,
    started: float,
    status: str,
    summary: str,
) -> list[dict[str, Any]]:

    event = {
        "node": node,
        "status": status,
        "duration_ms": round(
            (time.perf_counter() - started) * 1000,
            2,
        ),
        "summary": summary,
    }

    return [
        *state.get("execution_trace", []),
        event,
    ]


def _tool_data(result) -> dict:
    if result.status != "success":
        raise ValueError(
            f"{result.error_code}: {result.message}"
        )

    return result.data


def load_claim(
    state: ClaimAssessmentState,
) -> dict:

    started = time.perf_counter()

    claim_id = state["claim_id"]

    result = get_claim_details(claim_id)

    if result.status != "success":

        return {
            "claim": {},
            "status": "error",
            "errors": [
                *state.get("errors", []),
                result.error_code or "CLAIM_LOOKUP_FAILED",
            ],
            "execution_trace": _record_event(
                state,
                "load_claim",
                started,
                "error",
                "Claim lookup failed",
            ),
        }

    return {
        "claim": result.data,
        "status": "in_progress",
        "execution_trace": _record_event(
            state,
            "load_claim",
            started,
            "success",
            "Claim details loaded",
        ),
    }


def check_policy(
    state: ClaimAssessmentState,
) -> dict:

    started = time.perf_counter()

    claim = state.get("claim", {})

    if not claim:
        return {
            "policy_result": {},
            "errors": [
                *state.get("errors", []),
                "CLAIM_DATA_MISSING",
            ],
            "status": "error",
            "execution_trace": _record_event(
                state,
                "check_policy",
                started,
                "error",
                "Claim data unavailable",
            ),
        }

    result = lookup_policy_coverage(
        policy_number=claim["policy_number"],
        incident_date=claim["incident_date"],
        damage_type=claim["damage_type"],
    )

    if result.status != "success":

        return {
            "policy_result": {},
            "status": "error",
            "errors": [
                *state.get("errors", []),
                result.error_code or "COVERAGE_LOOKUP_FAILED",
            ],
            "execution_trace": _record_event(
                state,
                "check_policy",
                started,
                "error",
                "Policy lookup failed",
            ),
        }

    return {
        "policy_result": result.data,
        "execution_trace": _record_event(
            state,
            "check_policy",
            started,
            "success",
            "Deterministic coverage assessment completed",
        ),
    }


def retrieve_evidence(
    state: ClaimAssessmentState,
) -> dict:

    started = time.perf_counter()

    claim = state.get("claim", {})
    role = state.get("role")

    try:
        build_access_filter(
            role=role,
            source_types=["policy", "sop"],
        )

        query = (
            f"Motor insurance coverage and claim processing "
            f"for {claim.get('damage_type', '')} "
            f"under policy {claim.get('policy_number', '')}. "
            f"Required evidence and exclusions."
        )

        documents = dense_retrieve(
            question=query,
            top_k=8,
            source_types=["policy", "sop"],
            role=role,
        )

        evidence = []

        for doc in documents:

            metadata = doc.metadata

            evidence.append({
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
            "retrieved_evidence": evidence,
            "execution_trace": _record_event(
                state,
                "retrieve_evidence",
                started,
                "success",
                f"Retrieved {len(evidence)} authorized chunks",
            ),
        }

    except Exception as exc:

        return {
            "retrieved_evidence": [],
            "errors": [
                *state.get("errors", []),
                f"EVIDENCE_RETRIEVAL_ERROR: {type(exc).__name__}",
            ],
            "status": "error",
            "execution_trace": _record_event(
                state,
                "retrieve_evidence",
                started,
                "error",
                "Authorized evidence retrieval failed",
            ),
        }


def calculate_estimate(
    state: ClaimAssessmentState,
) -> dict:

    started = time.perf_counter()

    claim = state.get("claim", {})

    if not claim:
        return {
            "estimate": {},
            "status": "error",
            "errors": [
                *state.get("errors", []),
                "CLAIM_DATA_MISSING",
            ],
            "execution_trace": _record_event(
                state,
                "calculate_estimate",
                started,
                "error",
                "Claim data unavailable",
            ),
        }

    result = calculate_repair_estimate(
        damage_type=claim["damage_type"],
        vehicle_type=claim["vehicle_type"],
        severity=claim["severity"],
    )

    if result.status != "success":

        return {
            "estimate": {},
            "status": "error",
            "errors": [
                *state.get("errors", []),
                result.error_code or "ESTIMATE_FAILED",
            ],
            "execution_trace": _record_event(
                state,
                "calculate_estimate",
                started,
                "error",
                "Repair estimate failed",
            ),
        }

    return {
        "estimate": result.data,
        "execution_trace": _record_event(
            state,
            "calculate_estimate",
            started,
            "success",
            "Indicative estimate calculated",
        ),
    }


def prepare_assessment(
    state: ClaimAssessmentState,
) -> dict:

    started = time.perf_counter()

    claim = state.get("claim", {})
    policy = state.get("policy_result", {})
    estimate = state.get("estimate", {})
    evidence = state.get("retrieved_evidence", [])

    missing_information = list(
        claim.get("evidence_missing", [])
    )

    citations = []

    for item in evidence:

        citation = {
            "document_id": item.get("document_id"),
            "chunk_id": item.get("chunk_id"),
            "page": item.get("page"),
        }

        if citation not in citations:
            citations.append(citation)

    report = {
        "claim_id": state.get("claim_id"),
        "summary": claim.get("reported_description"),
        "claim_status": claim.get("claim_status"),
        "policy_status": (
            "active"
            if policy.get("policy_active_on_date")
            else "inactive"
        ),
        "coverage_result": policy.get("coverage_result"),
        "coverage_explanation": policy.get("explanation"),
        "deterministic_rule_ids": policy.get(
            "deterministic_rule_ids", []
        ),
        "citations": citations,
        "missing_evidence": missing_information,
        "estimate": estimate,
        "uncertainty": (
            "Preliminary assessment only. "
            "Policy conditions, exclusions and evidence "
            "require human verification."
        ),
    }

    return {
        "missing_information": missing_information,
        "preliminary_report": report,
        "execution_trace": _record_event(
            state,
            "prepare_assessment",
            started,
            "success",
            "Structured preliminary report prepared",
        ),
    }


def route_assessment(
    state: ClaimAssessmentState,
) -> dict:

    started = time.perf_counter()

    claim = state.get("claim", {})
    policy = state.get("policy_result", {})
    missing = state.get("missing_information", [])

    if state.get("status") == "error" or not claim:
        route = "error"

    elif not policy.get("policy_active_on_date", False):
        route = "needs_review"

    elif missing:
        route = "needs_information"

    else:
        route = "ready_for_human_review"

    return {
        "status": route,
        "next_route": route,
        "execution_trace": _record_event(
            state,
            "route_assessment",
            started,
            "success",
            f"Assessment routed to {route}",
        ),
    }