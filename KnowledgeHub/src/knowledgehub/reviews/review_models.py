from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, model_validator


ReviewDecisionType = Literal[
    "approve",
    "override",
    "request_more_information",
]


class CreateReviewRequest(BaseModel):
    claim_id: str = Field(min_length=1)
    session_id: str = Field(min_length=1)
    preliminary_recommendation: str
    rationale: str
    evidence_references: list[dict] = Field(default_factory=list)


class ReviewDecisionRequest(BaseModel):
    decision: ReviewDecisionType
    reason: str | None = None
    new_recommendation: str | None = None
    missing_information: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_decision(self):

        if self.decision == "override":

            if not self.reason or not self.reason.strip():
                raise ValueError(
                    "Override requires a reason"
                )

            if (
                not self.new_recommendation
                or not self.new_recommendation.strip()
            ):
                raise ValueError(
                    "Override requires a new recommendation"
                )

        if self.decision == "request_more_information":

            if not self.missing_information:
                raise ValueError(
                    "Missing information must be specified"
                )

        return self


class ReviewRecord(BaseModel):
    review_id: str
    claim_id: str
    user_id: str
    session_id: str

    original_recommendation: str
    current_recommendation: str

    rationale: str
    evidence_references: list[dict] = Field(default_factory=list)

    status: str = "awaiting_human_review"

    human_decision: dict | None = None

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )