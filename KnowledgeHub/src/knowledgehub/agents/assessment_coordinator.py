from knowledgehub.agents.specialist_schemas import (
    PolicySpecialistResult,
    EvidenceSpecialistResult,
    CoordinatorResult,
    Citation,
)


def assessment_coordinator(
    claim: dict,
    policy_result: dict,
    estimate: dict,
    policy_findings: PolicySpecialistResult,
    evidence_findings: EvidenceSpecialistResult,
) -> CoordinatorResult:

    claim_id = claim["claim_id"]

    policy_active = policy_result.get(
        "policy_active_on_date",
        False
    )

    missing_evidence = evidence_findings.missing_evidence

    if not policy_active:
        recommendation = "needs_review"

        rationale = (
            "The policy was not active on the incident date. "
            "Human review is required."
        )

    elif missing_evidence:
        recommendation = "needs_information"

        rationale = (
            "Required claim evidence is missing. "
            "Additional information must be collected "
            "before the assessment can progress."
        )

    else:
        recommendation = "ready_for_human_review"

        rationale = (
            "The preliminary assessment is ready "
            "for human review."
        )

    citations: list[Citation] = []

    seen = set()

    for citation in (
        policy_findings.citations
        + evidence_findings.citations
    ):

        key = (
            citation.document_id,
            citation.chunk_id,
            citation.page
        )

        if key not in seen:
            citations.append(citation)
            seen.add(key)

    return CoordinatorResult(
        claim_id=claim_id,
        policy_result=policy_result.copy(),
        policy_findings=policy_findings,
        evidence_findings=evidence_findings,
        estimate=estimate.copy(),
        preliminary_recommendation=recommendation,
        rationale=rationale,
        citations=citations,
        requires_human_review=True,
    )