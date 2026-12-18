from langgraph.graph import StateGraph, START, END
from langgraph.types import Command

from knowledgehub.workflows.claim_graph import (
    run_claim_assessment,
)

from knowledgehub.workflows.checkpointing import (
    get_checkpointer,
)

from knowledgehub.workflows.human_review_graph import (
    supervisor_node,
    policy_specialist_node,
    evidence_specialist_node,
    coordinator_node,
    human_review_node,
)

from knowledgehub.reviews.review_store import (
    create_review_request,
    get_review,
    submit_review_decision,
)

from knowledgehub.reviews.review_models import (
    ReviewDecisionRequest,
)


def get_review_config(review_id: str) -> dict:

    return {
        "configurable": {
            "thread_id": f"review:{review_id}"
        },
        "recursion_limit": 20,
    }


def build_review_pause_graph(checkpointer):

    from langgraph.graph import StateGraph, START, END

    from knowledgehub.workflows.claim_state import (
        ClaimAssessmentState,
    )

    from knowledgehub.workflows.human_review_graph import (
        human_review_node,
    )

    if checkpointer is None:
        raise ValueError("Checkpointer is required")

    workflow = StateGraph(ClaimAssessmentState)

    workflow.add_node(
        "human_review",
        human_review_node,
    )

    workflow.add_edge(
        START,
        "human_review",
    )

    workflow.add_edge(
        "human_review",
        END,
    )

    return workflow.compile(
        checkpointer=checkpointer
    )

def submit_for_review(
    claim_id: str,
    user_id: str,
    role: str,
    session_id: str,
):

    checkpointer = get_checkpointer()

    assessment = run_claim_assessment(
        claim_id=claim_id,
        user_id=user_id,
        role=role,
        session_id=session_id,
        checkpointer=checkpointer,
    )

    if assessment.get("status") == "error":
        raise ValueError(
            "Preliminary claim assessment failed"
        )

    state = {
        **assessment,
        "supervisor_route": {},
        "policy_findings": {},
        "evidence_findings": {},
        "coordinator_result": {},
        "review_id": "",
        "original_recommendation": "",
        "human_decision": {},
    }

    # Execute specialist nodes before creating the review.
    specialist_nodes = [
        supervisor_node,
        policy_specialist_node,
        evidence_specialist_node,
        coordinator_node,
    ]

    for node in specialist_nodes:

        updates = node(state)

        if not isinstance(updates, dict):
            raise TypeError(
                "Specialist node must return a dictionary"
            )

        state.update(updates)

    coordinator = state.get(
        "coordinator_result", {}
    )

    recommendation = coordinator.get(
        "preliminary_recommendation"
    )

    if not recommendation:
        raise ValueError(
            "Assessment coordinator did not return "
            "a preliminary recommendation"
        )

    review = create_review_request(
        claim_id=claim_id,
        user_id=user_id,
        session_id=session_id,
        preliminary_recommendation=recommendation,
        rationale=coordinator.get(
            "rationale",
            "Human review required",
        ),
        evidence_references=coordinator.get(
            "citations", []
        ),
    )

    # The review ID must exist before LangGraph interrupts.
    state["review_id"] = review.review_id

    state["original_recommendation"] = (
        review.original_recommendation
    )

    state["status"] = "awaiting_human_review"

    graph = build_review_pause_graph(
        checkpointer=checkpointer
    )

    config = get_review_config(
        review.review_id
    )

    graph.invoke(
        state,
        config=config,
    )

    snapshot = graph.get_state(config)

    if "human_review" not in snapshot.next:
        raise RuntimeError(
            "Human review workflow did not pause"
        )

    checkpoint_review_id = snapshot.values.get(
        "review_id"
    )

    if checkpoint_review_id != review.review_id:
        raise RuntimeError(
            "Review checkpoint ID mismatch"
        )

    return {
        "review_id": review.review_id,
        "claim_id": claim_id,
        "status": "awaiting_human_review",
        "original_recommendation": (
            review.original_recommendation
        ),
        "session_id": session_id,
        "coordinator_result": coordinator,
    }


def decide_review(
    review_id: str,
    reviewer_id: str,
    decision: ReviewDecisionRequest,
):

    if not reviewer_id or not reviewer_id.strip():
        raise PermissionError(
            "Reviewer identity is required"
        )

    review = get_review(review_id)

    if review.status != "awaiting_human_review":
        raise ValueError(
            "Review is not awaiting a decision"
        )

    checkpointer = get_checkpointer()

    graph = build_review_pause_graph(
        checkpointer=checkpointer
    )

    config = get_review_config(review_id)

    snapshot = graph.get_state(config)

    if "human_review" not in snapshot.next:
        raise ValueError(
            "Matching paused checkpoint not found"
        )

    checkpoint_state = snapshot.values

    if checkpoint_state.get("review_id") != review_id:
        raise PermissionError(
            "Review checkpoint mismatch"
        )

    if checkpoint_state.get("claim_id") != review.claim_id:
        raise PermissionError(
            "Claim checkpoint mismatch"
        )

    if (
        checkpoint_state.get("original_recommendation")
        != review.original_recommendation
    ):
        raise ValueError(
            "Original recommendation mismatch"
        )

    decision_data = {
        **decision.model_dump(),
        "reviewer_id": reviewer_id,
    }

    result = graph.invoke(
        Command(resume=decision_data),
        config=config,
    )

    human_decision = result.get(
        "human_decision", {}
    )

    if human_decision.get("decision") != decision.decision:
        raise RuntimeError(
            "Workflow resume did not complete correctly"
        )

    expected_status = (
        "needs_information"
        if decision.decision == "request_more_information"
        else "review_completed"
    )

    if result.get("status") != expected_status:
        raise RuntimeError(
            "Unexpected workflow status after resume"
        )

    updated_review = submit_review_decision(
        review_id=review_id,
        reviewer_id=reviewer_id,
        decision=decision,
    )

    return {
        "review_id": review_id,
        "claim_id": review.claim_id,
        "status": updated_review.status,
        "original_recommendation": (
            updated_review.original_recommendation
        ),
        "current_recommendation": (
            updated_review.current_recommendation
        ),
        "human_decision": updated_review.human_decision,
        "workflow_status": result.get("status"),
    }