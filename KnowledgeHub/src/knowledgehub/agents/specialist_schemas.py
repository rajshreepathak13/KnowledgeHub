from typing import Literal

from pydantic import BaseModel, Field


class Citation(BaseModel):
    document_id: str
    chunk_id: str
    page: str | int | None = None


class PolicySpecialistResult(BaseModel):
    applicable_clauses: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    summary: str = ""
    requires_review: bool = True


class EvidenceSpecialistResult(BaseModel):
    required_evidence: list[str] = Field(default_factory=list)
    present_evidence: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    next_process_step: str = ""
    citations: list[Citation] = Field(default_factory=list)


class CoordinatorResult(BaseModel):
    claim_id: str
    policy_result: dict
    policy_findings: PolicySpecialistResult
    evidence_findings: EvidenceSpecialistResult
    estimate: dict = Field(default_factory=dict)

    preliminary_recommendation: Literal[
        "needs_review",
        "needs_information",
        "ready_for_human_review",
    ]

    rationale: str
    citations: list[Citation] = Field(default_factory=list)
    requires_human_review: bool = True


class SupervisorRoute(BaseModel):
    selected_agents: list[
        Literal[
            "policy_specialist",
            "evidence_specialist",
            "assessment_coordinator",
        ]
    ] = Field(default_factory=list)

    routing_reason: str
    requires_human_review: bool = True