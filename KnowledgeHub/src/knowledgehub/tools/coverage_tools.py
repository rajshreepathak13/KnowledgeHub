import json
from datetime import date
from pathlib import Path

from pydantic import ValidationError

from knowledgehub.schemas.claims import PolicyCoverageRequest
from knowledgehub.tools.tool_results import (
    tool_success,
    tool_failure,
)


DATA_DIR = Path(__file__).resolve().parents[3] / "data" / "synthetic_db"


def load_json(filename):
    with open(DATA_DIR / filename, "r", encoding="utf-8") as file:
        return json.load(file)


def lookup_policy_coverage(
    policy_number: str,
    incident_date: str,
    damage_type: str
):

    tool_name = "lookup_policy_coverage"

    # Step 1: Validate inputs
    try:
        request = PolicyCoverageRequest(
            policy_number=policy_number,
            incident_date=incident_date,
            damage_type=damage_type
        )

    except ValidationError as exc:
        return tool_failure(
            tool_name,
            "INVALID_INPUT",
            str(exc)
        )

    # Step 2: Load synthetic policy data and rules
    try:
        policies = load_json("policies.json")
        rules_data = load_json("coverage_rules.json")

    except (OSError, json.JSONDecodeError) as exc:
        return tool_failure(
            tool_name,
            "DATA_ERROR",
            str(exc)
        )

    # Step 3: Find policy
    policy = next(
        (
            item for item in policies
            if item["policy_number"] == request.policy_number
        ),
        None
    )

    if policy is None:
        return tool_failure(
            tool_name,
            "POLICY_NOT_FOUND",
            "Policy number not found"
        )

    # Step 4: Read applicable rule definitions
    rules = {
        rule["rule_id"]: rule
        for rule in rules_data["rules"]
    }

    incident = request.incident_date

    effective = date.fromisoformat(
        policy["effective_date"]
    )

    expiry = date.fromisoformat(
        policy["expiry_date"]
    )

    cancellation = policy.get(
        "cancelled_effective_date"
    )

    policy_type = policy["policy_type"]

    damage = request.damage_type.strip().lower()

    applied_rules = []
    exclusions_checked = []
    coverage_result = "needs_review"
    explanation = "Coverage requires further review."

    # Step 5: Check policy period
    policy_active = effective <= incident <= expiry

    if not policy_active:

        applied_rules.append("PERIOD-001")

        coverage_result = "not_covered"

        explanation = rules["PERIOD-001"]["reason"]

    # Step 6: Check cancellation
    elif (
        cancellation
        and incident >= date.fromisoformat(cancellation)
    ):

        policy_active = False

        applied_rules.append("CANCEL-001")

        coverage_result = "not_covered"

        explanation = rules["CANCEL-001"]["reason"]

    # Step 7: Check third-party-only policy
    elif policy_type == "third_party_only":

        applied_rules.append("TP-OWN-001")

        exclusions_checked.append("own_vehicle_damage")

        coverage_result = "not_covered"

        explanation = rules["TP-OWN-001"]["reason"]

    # Step 8: Check mechanical breakdown
    elif damage in {"engine_failure", "wear_and_tear"}:

        applied_rules.append("WEAR-001")

        exclusions_checked.append(
            "standalone_mechanical_breakdown"
        )

        coverage_result = "not_covered"

        explanation = rules["WEAR-001"]["reason"]

    # Step 9: Check theft
    elif damage == "theft":

        applied_rules.append("THEFT-001")

        coverage_result = "needs_review"

        explanation = rules["THEFT-001"]["reason"]

    # Step 10: Check fire damage
    elif damage == "fire_damage":

        applied_rules.append("FIRE-001")

        coverage_result = "needs_review"

        explanation = rules["FIRE-001"]["reason"]

    # Step 11: Check accidental body damage
    elif damage in {
        "front_bumper",
        "rear_bumper",
        "rear_door",
        "side_mirror",
        "front_fender",
        "windscreen"
    }:

        applied_rules.append("OD-ACC-001")

        coverage_result = "needs_review"

        explanation = rules["OD-ACC-001"]["reason"]

    # Step 12: Return deterministic assessment
    return tool_success(
        tool_name=tool_name,
        data={
            "policy_number": request.policy_number,
            "policy_type": policy_type,
            "incident_date": incident.isoformat(),
            "damage_type": damage,
            "policy_active_on_date": policy_active,
            "coverage_result": coverage_result,
            "applicable_clause_ids": [
                policy["document_id"]
            ],
            "exclusions_checked": exclusions_checked,
            "deterministic_rule_ids": applied_rules,
            "explanation": explanation,
            "assessment_type": "preliminary"
        }
    )