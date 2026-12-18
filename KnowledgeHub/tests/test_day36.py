from unittest.mock import patch

import pytest

from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from knowledgehub.api.main import app

from knowledgehub.workflows.claim_graph import (
    build_claim_graph,
    run_claim_assessment,
)

from knowledgehub.workflows.claim_nodes import (
    load_claim,
    check_policy,
    retrieve_evidence,
    calculate_estimate,
    prepare_assessment,
    route_assessment,
)

from knowledgehub.workflows.checkpointing import (
    get_workflow_config,
    get_checkpoint_state,
)


client = TestClient(app)


@pytest.fixture
def base_state():

    return {
        "claim_id": "CLM-1004",
        "claim": {},
        "policy_result": {},
        "retrieved_evidence": [],
        "estimate": {},
        "preliminary_report": {},
        "missing_information": [],
        "errors": [],
        "status": "pending",
        "user_id": "officer_001",
        "role": "claims_officer",
        "session_id": "test-session",
        "execution_trace": [],
    }


def test_load_claim(base_state):

    result = load_claim(base_state)

    assert result["claim"]["claim_id"] == "CLM-1004"
    assert result["status"] == "in_progress"


def test_unknown_claim(base_state):

    base_state["claim_id"] = "CLM-9999"

    result = load_claim(base_state)

    assert result["status"] == "error"
    assert "CLAIM_NOT_FOUND" in result["errors"]


def test_check_policy(base_state):

    base_state["claim"] = load_claim(
        base_state
    )["claim"]

    result = check_policy(base_state)

    assert result["policy_result"]["coverage_result"] == "needs_review"
    assert result["policy_result"]["policy_active_on_date"] is True


def test_calculate_estimate(base_state):

    base_state["claim"] = load_claim(
        base_state
    )["claim"]

    result = calculate_estimate(base_state)

    assert result["estimate"]["total"] == 29500.0


@patch(
    "knowledgehub.workflows.claim_nodes.dense_retrieve"
)
def test_retrieve_evidence(mock_retrieve, base_state):

    mock_retrieve.return_value = []

    base_state["claim"] = load_claim(
        base_state
    )["claim"]

    result = retrieve_evidence(base_state)

    assert result["retrieved_evidence"] == []


def test_prepare_assessment(base_state):

    base_state["claim"] = load_claim(
        base_state
    )["claim"]

    base_state["policy_result"] = {
        "policy_active_on_date": True,
        "coverage_result": "needs_review",
    }

    base_state["estimate"] = {
        "total": 29500.0
    }

    result = prepare_assessment(base_state)

    assert result["preliminary_report"]["claim_id"] == "CLM-1004"
    assert result["preliminary_report"]["estimate"]["total"] == 29500.0


def test_route_ready_for_review(base_state):

    base_state["claim"] = {
        "claim_id": "CLM-1004"
    }

    base_state["policy_result"] = {
        "policy_active_on_date": True
    }

    result = route_assessment(base_state)

    assert result["status"] == "ready_for_human_review"


def test_route_needs_information(base_state):

    base_state["claim"] = {
        "claim_id": "CLM-1004"
    }

    base_state["policy_result"] = {
        "policy_active_on_date": True
    }

    base_state["missing_information"] = [
        "police_report"
    ]

    result = route_assessment(base_state)

    assert result["status"] == "needs_information"


def test_route_expired_policy(base_state):

    base_state["claim"] = {
        "claim_id": "CLM-1005"
    }

    base_state["policy_result"] = {
        "policy_active_on_date": False
    }

    result = route_assessment(base_state)

    assert result["status"] == "needs_review"


def test_route_error(base_state):

    base_state["status"] = "error"

    result = route_assessment(base_state)

    assert result["status"] == "error"


def test_graph_compilation():

    graph = build_claim_graph()

    assert graph is not None


@patch(
    "knowledgehub.workflows.claim_nodes.dense_retrieve"
)
def test_complete_workflow(mock_retrieve):

    mock_retrieve.return_value = []

    result = run_claim_assessment(
        claim_id="CLM-1004",
        user_id="officer_001",
        role="claims_officer",
        session_id="workflow-test",
        checkpointer=InMemorySaver(),
    )

    assert result["claim"]["claim_id"] == "CLM-1004"
    assert result["estimate"]["total"] == 29500.0
    assert result["status"] == "needs_information"
    assert result["preliminary_report"]


@patch(
    "knowledgehub.workflows.claim_nodes.dense_retrieve"
)
def test_expired_policy_workflow(mock_retrieve):

    mock_retrieve.return_value = []

    result = run_claim_assessment(
        claim_id="CLM-1005",
        user_id="officer_001",
        role="claims_officer",
        session_id="expired-test",
        checkpointer=InMemorySaver(),
    )

    assert result["policy_result"]["policy_active_on_date"] is False
    assert result["status"] == "needs_review"


def test_unknown_claim_early_exit():

    result = run_claim_assessment(
        claim_id="CLM-9999",
        user_id="officer_001",
        role="claims_officer",
        session_id="unknown-test",
        checkpointer=InMemorySaver(),
    )

    assert result["status"] == "error"
    assert "CLAIM_NOT_FOUND" in result["errors"]
    assert result["policy_result"] == {}


def test_invalid_role():

    with pytest.raises(PermissionError):
        run_claim_assessment(
            claim_id="CLM-1004",
            user_id="officer_001",
            role="unknown",
            session_id="invalid-role",
        )


def test_missing_user():

    with pytest.raises(PermissionError):
        run_claim_assessment(
            claim_id="CLM-1004",
            user_id="",
            role="claims_officer",
            session_id="missing-user",
        )


def test_checkpoint_config():

    config = get_workflow_config(
        user_id="officer_001",
        session_id="session-001",
        claim_id="CLM-1004",
    )

    assert config["configurable"]["thread_id"] == (
        "officer_001:session-001:CLM-1004"
    )


@patch(
    "knowledgehub.workflows.claim_nodes.dense_retrieve"
)
def test_checkpoint_persistence(mock_retrieve):

    mock_retrieve.return_value = []

    saver = InMemorySaver()

    graph = build_claim_graph(
        checkpointer=saver
    )

    initial_state = {
        "claim_id": "CLM-1004",
        "claim": {},
        "policy_result": {},
        "retrieved_evidence": [],
        "estimate": {},
        "preliminary_report": {},
        "missing_information": [],
        "errors": [],
        "status": "pending",
        "user_id": "officer_001",
        "role": "claims_officer",
        "session_id": "checkpoint-test",
        "execution_trace": [],
    }

    config = get_workflow_config(
        user_id="officer_001",
        session_id="checkpoint-test",
        claim_id="CLM-1004",
    )

    graph.invoke(
        initial_state,
        config=config
    )

    checkpoint = get_checkpoint_state(
        graph=graph,
        user_id="officer_001",
        session_id="checkpoint-test",
        claim_id="CLM-1004",
    )

    assert checkpoint is not None
    assert checkpoint["state"]["claim_id"] == "CLM-1004"
    assert checkpoint["state"]["status"] == "needs_information"


def test_api_requires_identity():

    response = client.post(
        "/claims/CLM-1004/preliminary-assessment",
        params={
            "session_id": "test-session"
        }
    )

    assert response.status_code == 401


def test_api_requires_session():

    response = client.post(
        "/claims/CLM-1004/preliminary-assessment",
        headers={
            "x-demo-user": "officer-demo"
        }
    )

    assert response.status_code == 422

