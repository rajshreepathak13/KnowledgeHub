from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt

from knowledgehub.workflows.claim_state import ClaimAssessmentState

from knowledgehub.agents.supervisor import supervisor_route
from knowledgehub.agents.policy_specialist import policy_specialist
from knowledgehub.agents.evidence_specialist import evidence_specialist
from knowledgehub.agents.assessment_coordinator import (
    assessment_coordinator,
)

from knowledgehub.agents.specialist_schemas import (
    PolicySpecialistResult,
    EvidenceSpecialistResult,
)


def supervisor_node(
    state: ClaimAssessmentState,
) -> dict:

    route = supervisor_route(
        claim=state.get("claim", {}),
        policy_result=state.get("policy_result", {}),
        retrieved_evidence=state.get("retrieved_evidence", []),
    )

    return {
        "supervisor_route": route.model_dump()
    }


def policy_specialist_node(
    state: ClaimAssessmentState,
) -> dict:

    selected = state.get(
        "supervisor_route", {}
    ).get("selected_agents", [])

    if "policy_specialist" not in selected:
        return {
            "policy_findings": {}
        }

    result = policy_specialist(
        claim=state["claim"],
        policy_result=state["policy_result"],
        retrieved_evidence=state.get(
            "retrieved_evidence", []
        ),
    )

    return {
        "policy_findings": result.model_dump()
    }


def evidence_specialist_node(
    state: ClaimAssessmentState,
) -> dict:

    selected = state.get(
        "supervisor_route", {}
    ).get("selected_agents", [])

    if "evidence_specialist" not in selected:
        return {
            "evidence_findings": {}
        }

    result = evidence_specialist(
        claim=state["claim"],
        retrieved_evidence=state.get(
            "retrieved_evidence", []
        ),
    )

    return {
        "evidence_findings": result.model_dump()
    }


def coordinator_node(
    state: ClaimAssessmentState,
) -> dict:

    policy_findings = PolicySpecialistResult(
        **state.get("policy_findings", {})
    )

    evidence_findings = EvidenceSpecialistResult(
        **state.get("evidence_findings", {})
    )

    result = assessment_coordinator(
        claim=state["claim"],
        policy_result=state["policy_result"],
        estimate=state.get("estimate", {}),
        policy_findings=policy_findings,
        evidence_findings=evidence_findings,
    )

    return {
        "coordinator_result": result.model_dump(),
        "original_recommendation": (
            result.preliminary_recommendation
        ),
    }


def human_review_node(
    state: ClaimAssessmentState,
) -> dict:

    if not state.get("review_id"):
        raise ValueError(
            "Review ID must be created before interruption"
        )

    review_payload = {
        "review_id": state["review_id"],
        "claim_id": state["claim_id"],
        "original_recommendation": state.get(
            "original_recommendation"
        ),
        "coordinator_result": state.get(
            "coordinator_result", {}
        ),
    }

    decision = interrupt(review_payload)

    if decision["decision"] == "request_more_information":
        status = "needs_information"
    else:
        status = "review_completed"

    return {
        "human_decision": decision,
        "status": status,
    }


def build_human_review_graph(checkpointer):

    if checkpointer is None:
        raise ValueError(
            "A checkpointer is required for human review"
        )

    workflow = StateGraph(ClaimAssessmentState)

    workflow.add_node(
        "supervisor",
        supervisor_node
    )

    workflow.add_node(
        "policy_specialist",
        policy_specialist_node
    )

    workflow.add_node(
        "evidence_specialist",
        evidence_specialist_node
    )

    workflow.add_node(
        "assessment_coordinator",
        coordinator_node
    )

    workflow.add_node(
        "human_review",
        human_review_node
    )

    workflow.add_edge(
        START,
        "supervisor"
    )

    workflow.add_edge(
        "supervisor",
        "policy_specialist"
    )

    workflow.add_edge(
        "policy_specialist",
        "evidence_specialist"
    )

    workflow.add_edge(
        "evidence_specialist",
        "assessment_coordinator"
    )

    workflow.add_edge(
        "assessment_coordinator",
        "human_review"
    )

    workflow.add_edge(
        "human_review",
        END
    )

    return workflow.compile(
        checkpointer=checkpointer
    )