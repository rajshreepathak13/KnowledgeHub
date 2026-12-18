from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError

from knowledgehub.schemas.claims import (
    ClaimDetailsRequest,
    PolicyCoverageRequest,
    RepairEstimateRequest,
)
from knowledgehub.tools.claim_tools import get_claim_details
from knowledgehub.tools.coverage_tools import lookup_policy_coverage
from knowledgehub.tools.estimate_tools import calculate_repair_estimate
from knowledgehub.agents.gemini_tool_adapter import (
    execute_tool,
    run_claims_assistant,
)


def test_claim_schema():
    request = ClaimDetailsRequest(claim_id="CLM-1004")
    assert request.claim_id == "CLM-1004"


def test_invalid_claim_schema():
    with pytest.raises(ValidationError):
        ClaimDetailsRequest(claim_id="")


def test_policy_schema():
    request = PolicyCoverageRequest(
        policy_number="POLICY-5004",
        incident_date="2026-10-18",
        damage_type="front_bumper",
    )
    assert request.incident_date.isoformat() == "2026-10-18"


def test_invalid_incident_date():
    with pytest.raises(ValidationError):
        PolicyCoverageRequest(
            policy_number="POLICY-5004",
            incident_date="invalid-date",
            damage_type="front_bumper",
        )


def test_estimate_schema():
    request = RepairEstimateRequest(
        damage_type="FRONT_BUMPER",
        vehicle_type="HATCHBACK",
        severity="MODERATE",
    )
    assert request.damage_type == "front_bumper"
    assert request.vehicle_type == "hatchback"
    assert request.severity == "moderate"


def test_get_existing_claim():
    result = get_claim_details("CLM-1004")

    assert result.status == "success"
    assert result.data["claim_id"] == "CLM-1004"
    assert result.data["policy_number"] == "POLICY-5004"
    assert result.data["damage_type"] == "front_bumper"


def test_claim_not_found():
    result = get_claim_details("CLM-9999")

    assert result.status == "error"
    assert result.error_code == "CLAIM_NOT_FOUND"


def test_invalid_claim_id():
    result = get_claim_details("")

    assert result.status == "error"
    assert result.error_code == "INVALID_INPUT"


def test_active_comprehensive_policy():
    result = lookup_policy_coverage(
        policy_number="POLICY-5004",
        incident_date="2026-10-18",
        damage_type="front_bumper",
    )

    assert result.status == "success"
    assert result.data["policy_active_on_date"] is True
    assert result.data["coverage_result"] == "needs_review"
    assert "OD-ACC-001" in result.data["deterministic_rule_ids"]


def test_third_party_own_damage():
    result = lookup_policy_coverage(
        policy_number="POLICY-5002",
        incident_date="2026-03-18",
        damage_type="front_bumper",
    )

    assert result.status == "success"
    assert result.data["coverage_result"] == "not_covered"
    assert "TP-OWN-001" in result.data["deterministic_rule_ids"]


def test_expired_policy():
    result = lookup_policy_coverage(
        policy_number="POLICY-5005",
        incident_date="2026-02-12",
        damage_type="side_mirror",
    )

    assert result.status == "success"
    assert result.data["policy_active_on_date"] is False
    assert result.data["coverage_result"] == "not_covered"
    assert "PERIOD-001" in result.data["deterministic_rule_ids"]


def test_cancelled_policy():
    result = lookup_policy_coverage(
        policy_number="POLICY-5007",
        incident_date="2026-08-12",
        damage_type="front_fender",
    )

    assert result.status == "success"
    assert result.data["policy_active_on_date"] is False
    assert result.data["coverage_result"] == "not_covered"
    assert "CANCEL-001" in result.data["deterministic_rule_ids"]


def test_theft_coverage():
    result = lookup_policy_coverage(
        policy_number="POLICY-5008",
        incident_date="2026-08-03",
        damage_type="theft",
    )

    assert result.status == "success"
    assert result.data["coverage_result"] == "needs_review"
    assert "THEFT-001" in result.data["deterministic_rule_ids"]


def test_mechanical_breakdown():
    result = lookup_policy_coverage(
        policy_number="POLICY-5009",
        incident_date="2026-09-11",
        damage_type="engine_failure",
    )

    assert result.status == "success"
    assert result.data["coverage_result"] == "not_covered"
    assert "WEAR-001" in result.data["deterministic_rule_ids"]


def test_policy_not_found():
    result = lookup_policy_coverage(
        policy_number="POLICY-9999",
        incident_date="2026-10-18",
        damage_type="front_bumper",
    )

    assert result.status == "error"
    assert result.error_code == "POLICY_NOT_FOUND"


def test_repair_estimate():
    result = calculate_repair_estimate(
        damage_type="front_bumper",
        vehicle_type="hatchback",
        severity="moderate",
    )

    assert result.status == "success"
    assert result.data["currency"] == "INR"
    assert result.data["total"] > 0
    assert result.data["assessment_type"] == "preliminary"


def test_repair_estimate_deterministic():
    first = calculate_repair_estimate(
        "front_bumper",
        "hatchback",
        "moderate",
    )

    second = calculate_repair_estimate(
        "front_bumper",
        "hatchback",
        "moderate",
    )

    assert first.status == "success"
    assert second.status == "success"
    assert first.data["total"] == second.data["total"]


def test_invalid_damage_type():
    result = calculate_repair_estimate(
        "unknown_damage",
        "hatchback",
        "moderate",
    )

    assert result.status == "error"
    assert result.error_code == "INVALID_DAMAGE_TYPE"


def test_invalid_vehicle_type():
    result = calculate_repair_estimate(
        "front_bumper",
        "unknown_vehicle",
        "moderate",
    )

    assert result.status == "error"
    assert result.error_code == "INVALID_VEHICLE_TYPE"


def test_invalid_severity():
    result = calculate_repair_estimate(
        "front_bumper",
        "hatchback",
        "unknown_severity",
    )

    assert result.status == "error"
    assert result.error_code == "INVALID_SEVERITY"


def test_execute_claim_tool():
    result = execute_tool(
        "get_claim_details",
        {"claim_id": "CLM-1004"},
    )

    assert result["status"] == "success"
    assert result["data"]["claim_id"] == "CLM-1004"


def test_execute_unknown_tool():
    result = execute_tool(
        "unknown_tool",
        {},
    )

    assert result["status"] == "error"
    assert result["error_code"] == "UNKNOWN_TOOL"


def test_execute_invalid_arguments():
    result = execute_tool(
        "lookup_policy_coverage",
        {
            "policy_number": "POLICY-5004",
            "incident_date": "invalid",
            "damage_type": "front_bumper",
        },
    )

    assert result["status"] == "error"
    assert result["error_code"] == "INVALID_ARGUMENTS"


def test_empty_question():
    with pytest.raises(ValueError):
        run_claims_assistant("")


def test_invalid_iteration_limit():
    with pytest.raises(ValueError):
        run_claims_assistant(
            "Review claim CLM-1004",
            max_iterations=0,
        )


@patch(
    "knowledgehub.agents.gemini_tool_adapter.ChatGoogleGenerativeAI"
)
def test_gemini_without_tool_calls(mock_llm_class):
    mock_llm = MagicMock()
    mock_llm_class.return_value = mock_llm

    mock_bound_llm = MagicMock()
    mock_llm.bind_tools.return_value = mock_bound_llm

    response = MagicMock()
    response.content = "Preliminary assessment completed."
    response.tool_calls = []

    mock_bound_llm.invoke.return_value = response

    result = run_claims_assistant(
        "Review claim CLM-1004"
    )

    assert result["completed"] is True
    assert result["iterations"] == 1
    assert result["tool_calls"] == []


@patch(
    "knowledgehub.agents.gemini_tool_adapter.ChatGoogleGenerativeAI"
)
def test_gemini_claim_tool_call(mock_llm_class):
    mock_llm = MagicMock()
    mock_llm_class.return_value = mock_llm

    mock_bound_llm = MagicMock()
    mock_llm.bind_tools.return_value = mock_bound_llm

    first_response = MagicMock()
    first_response.content = ""
    first_response.tool_calls = [
        {
            "name": "get_claim_details",
            "args": {"claim_id": "CLM-1004"},
            "id": "call_001",
        }
    ]

    final_response = MagicMock()
    final_response.content = (
        "Claim CLM-1004 is under review. "
        "This is a preliminary assessment."
    )
    final_response.tool_calls = []

    mock_bound_llm.invoke.side_effect = [
        first_response,
        final_response,
    ]

    result = run_claims_assistant(
        "Review claim CLM-1004"
    )

    assert result["completed"] is True
    assert len(result["tool_calls"]) == 1
    assert result["tool_calls"][0]["tool_name"] == "get_claim_details"
    assert result["tool_calls"][0]["result"]["status"] == "success"


@patch(
    "knowledgehub.agents.gemini_tool_adapter.ChatGoogleGenerativeAI"
)
def test_gemini_tool_failure(mock_llm_class):
    mock_llm = MagicMock()
    mock_llm_class.return_value = mock_llm

    mock_bound_llm = MagicMock()
    mock_llm.bind_tools.return_value = mock_bound_llm

    first_response = MagicMock()
    first_response.content = ""
    first_response.tool_calls = [
        {
            "name": "get_claim_details",
            "args": {"claim_id": "CLM-9999"},
            "id": "call_002",
        }
    ]

    final_response = MagicMock()
    final_response.content = "Claim not found."
    final_response.tool_calls = []

    mock_bound_llm.invoke.side_effect = [
        first_response,
        final_response,
    ]

    result = run_claims_assistant(
        "Review claim CLM-9999"
    )

    assert result["completed"] is True
    assert result["tool_calls"][0]["result"]["status"] == "error"
    assert (
        result["tool_calls"][0]["result"]["error_code"]
        == "CLAIM_NOT_FOUND"
    )


@patch(
    "knowledgehub.agents.gemini_tool_adapter.ChatGoogleGenerativeAI"
)
def test_gemini_iteration_limit(mock_llm_class):
    mock_llm = MagicMock()
    mock_llm_class.return_value = mock_llm

    mock_bound_llm = MagicMock()
    mock_llm.bind_tools.return_value = mock_bound_llm

    response = MagicMock()
    response.content = ""
    response.tool_calls = [
        {
            "name": "get_claim_details",
            "args": {"claim_id": "CLM-1004"},
            "id": "call_003",
        }
    ]

    mock_bound_llm.invoke.return_value = response

    result = run_claims_assistant(
        "Review claim CLM-1004",
        max_iterations=2,
    )

    assert result["completed"] is False
    assert result["iterations"] == 2