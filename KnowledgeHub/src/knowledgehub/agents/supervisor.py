from knowledgehub.agents.specialist_schemas import (
    SupervisorRoute,
)


def supervisor_route(
    claim: dict,
    policy_result: dict,
    retrieved_evidence: list[dict],
) -> SupervisorRoute:

    if not claim:
        return SupervisorRoute(
            selected_agents=[],
            routing_reason=(
                "Claim details are unavailable. "
                "Specialist assessment cannot proceed."
            ),
            requires_human_review=True,
        )

    available_source_types = {
        item.get("source_type")
        for item in retrieved_evidence
    }

    selected_agents = []

    if "policy" in available_source_types:
        selected_agents.append(
            "policy_specialist"
        )

    if "sop" in available_source_types:
        selected_agents.append(
            "evidence_specialist"
        )

    selected_agents.append(
        "assessment_coordinator"
    )

    return SupervisorRoute(
        selected_agents=selected_agents,
        routing_reason=(
            "Supervisor selected specialists based on "
            "available authorized evidence and claim facts."
        ),
        requires_human_review=True,
    )