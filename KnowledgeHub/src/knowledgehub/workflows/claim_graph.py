from uuid import uuid4

from langgraph.graph import StateGraph, START, END

from knowledgehub.workflows.claim_state import (
    ClaimAssessmentState,
)

from knowledgehub.workflows.claim_nodes import (
    load_claim,
    check_policy,
    retrieve_evidence,
    calculate_estimate,
    prepare_assessment,
    route_assessment,
)


MAX_STEPS = 12


def check_workflow_status(
    state: ClaimAssessmentState,
) -> str:

    if state.get("status") == "error":
        return "end"

    return "continue"


def build_claim_graph(checkpointer=None):

    workflow = StateGraph(ClaimAssessmentState)

    workflow.add_node(
        "load_claim",
        load_claim,
    )

    workflow.add_node(
        "check_policy",
        check_policy,
    )

    workflow.add_node(
        "retrieve_evidence",
        retrieve_evidence,
    )

    workflow.add_node(
        "calculate_estimate",
        calculate_estimate,
    )

    workflow.add_node(
        "prepare_assessment",
        prepare_assessment,
    )

    workflow.add_node(
        "route_assessment",
        route_assessment,
    )

    workflow.add_edge(
        START,
        "load_claim",
    )

    workflow.add_conditional_edges(
        "load_claim",
        check_workflow_status,
        {
            "continue": "check_policy",
            "end": END,
        },
    )

    workflow.add_conditional_edges(
        "check_policy",
        check_workflow_status,
        {
            "continue": "retrieve_evidence",
            "end": END,
        },
    )

    workflow.add_conditional_edges(
        "retrieve_evidence",
        check_workflow_status,
        {
            "continue": "calculate_estimate",
            "end": END,
        },
    )

    workflow.add_conditional_edges(
        "calculate_estimate",
        check_workflow_status,
        {
            "continue": "prepare_assessment",
            "end": END,
        },
    )

    workflow.add_edge(
        "prepare_assessment",
        "route_assessment",
    )

    workflow.add_edge(
        "route_assessment",
        END,
    )

    return workflow.compile(
        checkpointer=checkpointer
    )


def run_claim_assessment(
    claim_id: str,
    user_id: str,
    role: str,
    session_id: str,
    checkpointer=None,
    trace_id: str | None = None,
):

    if not claim_id or not claim_id.strip():
        raise ValueError(
            "claim_id is required"
        )

    if not user_id or not user_id.strip():
        raise PermissionError(
            "Trusted user identity required"
        )

    if role not in {
        "claims_officer",
        "claims_reviewer",
    }:
        raise PermissionError(
            "Invalid or missing role"
        )

    if not session_id or not session_id.strip():
        raise ValueError(
            "session_id is required"
        )

    graph = build_claim_graph(
        checkpointer=checkpointer
    )

    initial_state: ClaimAssessmentState = {
        "claim_id": claim_id.strip(),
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

        "supervisor_route": {},
        "policy_findings": {},
        "evidence_findings": {},
        "coordinator_result": {},

        "review_id": "",
        "original_recommendation": "",
        "human_decision": {},

        "next_route": "",
        "current_node": "",
        "step_count": 0,
        "max_steps": MAX_STEPS,

        "trace_id": trace_id or str(uuid4()),
        "execution_trace": [],
    }

    config = {
        "configurable": {
            "thread_id": (
                f"assessment:{user_id}:{session_id}:{claim_id}"
            )
        },
        "recursion_limit": MAX_STEPS,
    }

    result = graph.invoke(
        initial_state,
        config=config,
    )

    return result
