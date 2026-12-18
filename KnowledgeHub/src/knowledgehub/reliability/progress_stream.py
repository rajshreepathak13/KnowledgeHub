import json
from datetime import datetime, timezone
from typing import Any, Iterator
from uuid import uuid4

from knowledgehub.workflows.claim_graph import build_claim_graph


ALLOWED_EVENTS = {
    "claim_loaded",
    "policy_checked",
    "evidence_retrieved",
    "estimate_calculated",
    "specialists_completed",
    "review_required",
    "completed",
    "failed",
}


EVENT_MESSAGES = {
    "claim_loaded": "Claim details retrieved.",
    "policy_checked": "Policy coverage checked.",
    "evidence_retrieved": "Supporting evidence retrieved.",
    "estimate_calculated": "Indicative repair estimate calculated.",
    "specialists_completed": "Specialist assessments completed.",
    "review_required": "Human review is required.",
    "completed": "Preliminary assessment completed.",
    "failed": "Workflow could not be completed.",
}


NODE_EVENTS = {
    "load_claim": "claim_loaded",
    "check_policy": "policy_checked",
    "retrieve_evidence": "evidence_retrieved",
    "calculate_estimate": "estimate_calculated",
    "prepare_assessment": "specialists_completed",
    "route_assessment": "review_required",
}


def create_execution_id() -> str:
    return str(uuid4())


def create_progress_event(
    event_type: str,
    claim_id: str,
    execution_id: str,
    details: dict[str, Any] | None = None,
    message: str | None = None,
) -> dict:

    if event_type not in ALLOWED_EVENTS:
        raise ValueError(f"Unsupported progress event: {event_type}")

    if not isinstance(claim_id, str) or not claim_id.strip():
        raise ValueError("claim_id is required")

    if not isinstance(execution_id, str) or not execution_id.strip():
        raise ValueError("execution_id is required")

    event = {
        "event": event_type,
        "claim_id": claim_id,
        "execution_id": execution_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "message": message if message is not None else EVENT_MESSAGES[event_type],
    }

    if details:
        allowed_details = {
            "status",
            "error_code",
            "retrieved_count",
            "review_id",
        }

        filtered_details = {
            key: value
            for key, value in details.items()
            if key in allowed_details
        }

        if filtered_details:
            event["details"] = filtered_details

    return event


def format_sse_event(event: dict) -> str:

    event_type = event["event"]

    if event_type not in ALLOWED_EVENTS:
        raise ValueError(f"Unsupported SSE event: {event_type}")

    payload = json.dumps(
        event,
        ensure_ascii=False,
        default=str,
    )

    return f"event: {event_type}\ndata: {payload}\n\n"


def format_sse(event: dict) -> str:
    return format_sse_event(event)


def get_progress_event_order(workflow_status: str) -> list[str]:

    normal_events = [
        "claim_loaded",
        "policy_checked",
        "evidence_retrieved",
        "estimate_calculated",
        "specialists_completed",
        "review_required",
    ]

    if workflow_status == "completed":
        return normal_events + ["completed"]

    if workflow_status == "failed":
        return ["failed"]

    if workflow_status == "awaiting_human_review":
        return normal_events

    raise ValueError(f"Unknown workflow status: {workflow_status}")


def stream_claim_assessment(
    claim_id: str,
    user_id: str,
    role: str,
    session_id: str,
) -> Iterator[str]:

    execution_id = create_execution_id()

    if not isinstance(claim_id, str) or not claim_id.strip():
        yield format_sse(
            create_progress_event(
                event_type="failed",
                claim_id="unknown",
                execution_id=execution_id,
                message="Claim ID is required.",
            )
        )
        return

    claim_id = claim_id.strip()

    if (
        not isinstance(user_id, str)
        or not user_id.strip()
        or role not in {"claims_officer", "claims_reviewer"}
    ):
        yield format_sse(
            create_progress_event(
                event_type="failed",
                claim_id=claim_id,
                execution_id=execution_id,
                message="Access denied.",
            )
        )
        return

    try:
        graph = build_claim_graph()

        initial_state = {
            "claim_id": claim_id,
            "claim": {},
            "policy_result": {},
            "retrieved_evidence": [],
            "estimate": {},
            "preliminary_report": {},
            "missing_information": [],
            "errors": [],
            "status": "pending",
            "user_id": user_id,
            "role": role,
            "session_id": session_id,
            "trace_id": execution_id,
            "execution_trace": [],
        }

        final_state = initial_state.copy()

        for update in graph.stream(
            initial_state,
            config={"recursion_limit": 12},
            stream_mode="updates",
        ):
            for node_name, node_result in update.items():

                if not isinstance(node_result, dict):
                    continue

                final_state.update(node_result)

                if (
                    node_result.get("status") == "error"
                    or node_result.get("errors")
                ):
                    yield format_sse(
                        create_progress_event(
                            event_type="failed",       
                            claim_id=claim_id,
                            execution_id=execution_id,
                            message="Assessment stopped due to an error.",
                        )
                    )
                    return

                event_type = NODE_EVENTS.get(node_name)

                if event_type:
                    yield format_sse(
                        create_progress_event(
                            event_type=event_type,
                            claim_id=claim_id,
                            execution_id=execution_id,
                        )
                    )

        if final_state.get("status") in {
            "needs_review",
            "needs_information",
            "ready_for_human_review",
        }:
            yield format_sse(
                create_progress_event(
                    event_type="completed",
                    claim_id=claim_id,
                    execution_id=execution_id,
                    message="Preliminary assessment prepared for human review.",
                )
            )

        else:
            yield format_sse(
                create_progress_event(
                    event_type="failed",
                    claim_id=claim_id,
                    execution_id=execution_id,
                    message="Assessment did not reach a valid review state.",
                )
            )

    except Exception:
        yield format_sse(
            create_progress_event(
                event_type="failed",
                claim_id=claim_id,
                execution_id=execution_id,
                message="Assessment execution failed.",
            )
        )