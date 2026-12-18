from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from pydantic import ValidationError

from knowledgehub.api.main import app

from knowledgehub.agents.specialist_schemas import (
    Citation,
    PolicySpecialistResult,
    EvidenceSpecialistResult,
)

from knowledgehub.agents.supervisor import supervisor_route

from knowledgehub.agents.assessment_coordinator import (
    assessment_coordinator,
)

from knowledgehub.reviews.review_models import (
    ReviewDecisionRequest,
)

from knowledgehub.reviews import review_store

from knowledgehub.reviews.review_store import (
    create_review_request,
    get_review,
    submit_review_decision,
)

from knowledgehub.reviews.audit import get_case_audit

from knowledgehub.reviews.review_service import (
    get_review_config,
    build_review_pause_graph,
)


client = TestClient(app)


@pytest.fixture
def review_record(tmp_path, monkeypatch):

    monkeypatch.setattr(
        review_store,
        "DB_PATH",
        tmp_path / "reviews.sqlite",
    )

    return create_review_request(
        claim_id="CLM-1004",
        user_id="officer_001",
        session_id="test-session",
        preliminary_recommendation="needs_information",
        rationale="Missing evidence",
        evidence_references=[],
    )


def test_supervisor_routing():

    route = supervisor_route(
        claim={"claim_id": "CLM-1004"},
        policy_result={"coverage_result": "needs_review"},
        retrieved_evidence=[
            {"source_type": "policy"},
            {"source_type": "sop"},
        ],
    )

    assert "policy_specialist" in route.selected_agents
    assert "evidence_specialist" in route.selected_agents
    assert "assessment_coordinator" in route.selected_agents


def test_supervisor_missing_claim():

    route = supervisor_route(
        claim={},
        policy_result={},
        retrieved_evidence=[],
    )

    assert route.selected_agents == []


def test_policy_specialist_schema():

    result = PolicySpecialistResult(
        applicable_clauses=["POL-001"],
        exclusions=["wear_and_tear"],
        citations=[
            Citation(
                document_id="POL-001",
                chunk_id="POL-001-chunk-0",
                page=1,
            )
        ],
    )

    assert result.requires_review is True
    assert len(result.citations) == 1


def test_evidence_specialist_schema():

    result = EvidenceSpecialistResult(
        required_evidence=["police_report"],
        present_evidence=["front_photo"],
        missing_evidence=["police_report"],
        next_process_step="Request missing report",
    )

    assert "police_report" in result.missing_evidence


def test_coordinator_needs_information():

    result = assessment_coordinator(
        claim={"claim_id": "CLM-1004"},
        policy_result={
            "policy_active_on_date": True,
            "coverage_result": "needs_review",
        },
        estimate={"total": 29500},
        policy_findings=PolicySpecialistResult(),
        evidence_findings=EvidenceSpecialistResult(
            missing_evidence=["police_report"]
        ),
    )

    assert result.preliminary_recommendation == "needs_information"
    assert result.requires_human_review is True


def test_coordinator_inactive_policy():

    result = assessment_coordinator(
        claim={"claim_id": "CLM-1005"},
        policy_result={
            "policy_active_on_date": False,
            "coverage_result": "not_covered",
        },
        estimate={},
        policy_findings=PolicySpecialistResult(),
        evidence_findings=EvidenceSpecialistResult(),
    )

    assert result.preliminary_recommendation == "needs_review"


def test_override_requires_reason():

    with pytest.raises(ValidationError):
        ReviewDecisionRequest(
            decision="override",
            new_recommendation="needs_review",
        )


def test_override_requires_recommendation():

    with pytest.raises(ValidationError):
        ReviewDecisionRequest(
            decision="override",
            reason="Additional evidence reviewed",
        )


def test_more_information_requires_items():

    with pytest.raises(ValidationError):
        ReviewDecisionRequest(
            decision="request_more_information",
            missing_information=[],
        )


def test_create_review(review_record):

    assert review_record.status == "awaiting_human_review"
    assert review_record.original_recommendation == "needs_information"


def test_approve_review(review_record):

    decision = ReviewDecisionRequest(
        decision="approve"
    )

    updated = submit_review_decision(
        review_id=review_record.review_id,
        reviewer_id="reviewer_001",
        decision=decision,
    )

    assert updated.status == "review_completed"
    assert updated.original_recommendation == "needs_information"


def test_override_review(review_record):

    decision = ReviewDecisionRequest(
        decision="override",
        reason="Additional review completed",
        new_recommendation="needs_review",
    )

    updated = submit_review_decision(
        review_id=review_record.review_id,
        reviewer_id="reviewer_001",
        decision=decision,
    )

    assert updated.status == "review_completed"
    assert updated.original_recommendation == "needs_information"
    assert updated.current_recommendation == "needs_review"


def test_request_more_information(review_record):

    decision = ReviewDecisionRequest(
        decision="request_more_information",
        missing_information=["police_report"],
    )

    updated = submit_review_decision(
        review_id=review_record.review_id,
        reviewer_id="reviewer_001",
        decision=decision,
    )

    assert updated.status == "needs_information"


def test_audit_trail(review_record):

    decision = ReviewDecisionRequest(
        decision="approve"
    )

    submit_review_decision(
        review_id=review_record.review_id,
        reviewer_id="reviewer_001",
        decision=decision,
    )

    audit = get_case_audit("CLM-1004")

    assert audit["total_events"] >= 2
    assert audit["events"][-1]["reviewer_id"] == "reviewer_001"


def test_graph_interrupt_resume():

    checkpointer = InMemorySaver()

    graph = build_review_pause_graph(
        checkpointer=checkpointer
    )

    review_id = "review-test-001"

    config = get_review_config(review_id)

    initial_state = {
        "claim_id": "CLM-1004",
        "review_id": review_id,
        "original_recommendation": "needs_information",
        "coordinator_result": {},
        "status": "awaiting_human_review",
    }

    graph.invoke(
        initial_state,
        config=config,
    )

    snapshot = graph.get_state(config)

    assert "human_review" in snapshot.next
    assert snapshot.values["review_id"] == review_id

    result = graph.invoke(
        Command(
            resume={
                "decision": "approve",
                "reviewer_id": "reviewer_001",
            }
        ),
        config=config,
    )

    assert result["status"] == "review_completed"
    assert result["human_decision"]["decision"] == "approve"

    final_snapshot = graph.get_state(config)

    assert final_snapshot.next == ()


def test_graph_request_more_information():

    checkpointer = InMemorySaver()

    graph = build_review_pause_graph(
        checkpointer=checkpointer
    )

    review_id = "review-test-002"

    config = get_review_config(review_id)

    initial_state = {
        "claim_id": "CLM-1004",
        "review_id": review_id,
        "original_recommendation": "needs_information",
        "coordinator_result": {},
        "status": "awaiting_human_review",
    }

    graph.invoke(
        initial_state,
        config=config,
    )

    snapshot = graph.get_state(config)

    assert "human_review" in snapshot.next
    assert snapshot.values["review_id"] == review_id

    result = graph.invoke(
        Command(
            resume={
                "decision": "request_more_information",
                "reviewer_id": "reviewer_001",
                "missing_information": ["police_report"],
            }
        ),
        config=config,
    )

    assert result["status"] == "needs_information"

    assert (
        result["human_decision"]["decision"]
        == "request_more_information"
    )

    final_snapshot = graph.get_state(config)

    assert final_snapshot.next == ()


def test_missing_identity():

    response = client.get(
        "/cases/CLM-1004/audit"
    )

    assert response.status_code == 401


def test_officer_cannot_access_audit():

    response = client.get(
        "/cases/CLM-1004/audit",
        headers={
            "x-demo-user": "officer-demo"
        },
    )

    assert response.status_code == 403


def test_officer_cannot_decide_review():

    response = client.post(
        "/reviews/test-review/decision",
        headers={
            "x-demo-user": "officer-demo"
        },
        json={
            "decision": "approve"
        },
    )

    assert response.status_code == 403


def test_submit_requires_identity():

    response = client.post(
        "/claims/CLM-1004/submit-for-review",
        params={
            "session_id": "test-session"
        },
    )

    assert response.status_code == 401


def test_submit_requires_session():

    response = client.post(
        "/claims/CLM-1004/submit-for-review",
        headers={
            "x-demo-user": "officer-demo"
        },
    )

    assert response.status_code == 422