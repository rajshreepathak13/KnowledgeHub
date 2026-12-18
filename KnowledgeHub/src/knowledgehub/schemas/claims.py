from datetime import date

from pydantic import BaseModel, Field, field_validator


class ClaimDetailsRequest(BaseModel):
    claim_id: str = Field(min_length=1)


class PolicyCoverageRequest(BaseModel):
    policy_number: str = Field(min_length=1)
    incident_date: date
    damage_type: str = Field(min_length=1)


class RepairEstimateRequest(BaseModel):
    damage_type: str = Field(min_length=1)
    vehicle_type: str = Field(min_length=1)
    severity: str = Field(min_length=1)


    @field_validator(
        "damage_type",
        "vehicle_type",
        "severity"
    )
    @classmethod
    def normalize_text(cls, value: str) -> str:
        return value.strip().lower()