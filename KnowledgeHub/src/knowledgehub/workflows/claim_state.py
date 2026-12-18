from typing import Any, Literal, TypedDict


AssessmentStatus = Literal[
    "pending",
    "in_progress",
    "needs_review",
    "needs_information",
    "ready_for_human_review",
    "awaiting_human_review",
    "review_completed",
    "error",
]


class ExecutionEvent(TypedDict):
    node: str
    status: str
    duration_ms: float
    summary: str


class ClaimAssessmentState(TypedDict, total=False):

    # Day 36 claim assessment
    claim_id: str
    claim: dict[str, Any]
    policy_result: dict[str, Any]
    retrieved_evidence: list[dict[str, Any]]
    estimate: dict[str, Any]
    preliminary_report: dict[str, Any]
    missing_information: list[str]
    errors: list[str]
    status: AssessmentStatus

    # Trusted user context
    user_id: str
    role: str
    session_id: str

    # Day 37 multi-agent findings
    supervisor_route: dict[str, Any]
    policy_findings: dict[str, Any]
    evidence_findings: dict[str, Any]
    coordinator_result: dict[str, Any]

    # Human review
    review_id: str
    original_recommendation: str
    human_decision: dict[str, Any]

    # Workflow control
    next_route: str
    current_node: str
    step_count: int
    max_steps: int

    # Observability
    trace_id: str
    execution_trace: list[ExecutionEvent]