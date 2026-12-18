import json
from pathlib import Path

from pydantic import ValidationError

from knowledgehub.schemas.claims import ClaimDetailsRequest
from knowledgehub.tools.tool_results import (
    tool_success,
    tool_failure,
)


DATA_PATH = (
    Path(__file__).resolve().parents[3]
    / "data"
    / "synthetic_db"
    / "claims.json"
)


def get_claim_details(claim_id: str):

    tool_name = "get_claim_details"

    # Step 1: Validate input
    try:
        request = ClaimDetailsRequest(
            claim_id=claim_id
        )

    except ValidationError as exc:
        return tool_failure(
            tool_name=tool_name,
            error_code="INVALID_INPUT",
            message=str(exc)
        )

    # Step 2: Load synthetic claims database
    try:
        with open(
            DATA_PATH,
            "r",
            encoding="utf-8"
        ) as file:
            claims = json.load(file)

    except (OSError, json.JSONDecodeError) as exc:
        return tool_failure(
            tool_name=tool_name,
            error_code="DATA_ERROR",
            message=str(exc)
        )

    # Step 3: Find matching claim
    claim = next(
        (
            item
            for item in claims
            if item["claim_id"] == request.claim_id
        ),
        None
    )

    # Step 4: Handle unknown claim ID
    if claim is None:
        return tool_failure(
            tool_name=tool_name,
            error_code="CLAIM_NOT_FOUND",
            message=f"Claim {request.claim_id} not found"
        )

    # Step 5: Return stored claim details
    return tool_success(
        tool_name=tool_name,
        data={
            "claim_id": claim["claim_id"],
            "policy_number": claim["policy_number"],
            "incident_date": claim["incident_date"],
            "claim_status": claim["claim_status"],
            "vehicle_type": claim["vehicle_type"],
            "damage_type": claim["damage_type"],
            "severity": claim["severity"],
            "reported_description": claim["reported_description"],
            "estimated_damage_amount": claim[
                "estimated_damage_amount"
            ],
            "assigned_team": claim["assigned_team"],
            "evidence_present": claim["evidence_present"],
            "evidence_missing": claim["evidence_missing"]
        }
    )