from fastapi import FastAPI, HTTPException, Header, Depends
from pydantic import BaseModel, Field

from knowledgehub.conversation.session_manager import (
    UserContext,
    session_manager,
)
from knowledgehub.rag.conversational_rag import conversational_answer
from knowledgehub.workflows.claim_graph import run_claim_assessment
from knowledgehub.workflows.checkpointing import get_checkpointer
from knowledgehub.reviews.review_models import ReviewDecisionRequest

from knowledgehub.reviews.review_service import (
    submit_for_review,
    decide_review,
)

from knowledgehub.reviews.audit import get_case_audit
from knowledgehub.reliability.streaming_api import (
    router as streaming_router,
)




app = FastAPI(
    title="KnowledgeHub API",
    description="Northstar Assurance Motor Claims Assistant",
    version="0.2.0",
)
app.include_router(streaming_router)


# Local development identities only.
# Replace with real authentication before deployment.
TEST_USERS = {
    "officer-demo": UserContext(
        user_id="officer_001",
        role="claims_officer",
    ),
    "reviewer-demo": UserContext(
        user_id="reviewer_001",
        role="claims_reviewer",
    ),
}


def get_current_user(
    x_demo_user: str | None = Header(default=None),
) -> UserContext:

    user = TEST_USERS.get(x_demo_user)

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid demo identity",
        )

    return user


class QueryRequest(BaseModel):
    question: str = Field(min_length=1)
    session_id: str | None = None
    source_types: list[str] | None = None
    department: str | None = None
    version: str | None = None
    effective_date: str | None = None
    top_k: int = Field(default=8, ge=1, le=20)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "KnowledgeHub",
    }


@app.post("/knowledge/session")
def create_session(
    user: UserContext = Depends(get_current_user),
):
    session_id = session_manager.create_session(user)

    return {
        "session_id": session_id,
    }


@app.post("/knowledge/query")
def knowledge_query(
    request: QueryRequest,
    user: UserContext = Depends(get_current_user),
):

    try:
        if request.session_id:
            session_id = request.session_id

            # Validate ownership before processing
            session_manager.get_session(
                session_id,
                user,
            )

        else:
            session_id = session_manager.create_session(user)

        result = conversational_answer(
            question=request.question,
            session_id=session_id,
            user=user,
            top_k=request.top_k,
            source_types=request.source_types,
            department=request.department,
            version=request.version,
            effective_date=request.effective_date,
        )

        return result

    except PermissionError as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        ) from exc

    except KeyError as exc:
        raise HTTPException(
            status_code=404,
            detail="Session not found",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Knowledge query failed",
        ) from exc
    
@app.post("/claims/{claim_id}/preliminary-assessment")
def preliminary_claim_assessment(
    claim_id: str,
    session_id: str,
    user: UserContext = Depends(get_current_user),
):

    try:
        session_manager.get_session(
            session_id,
            user,
        )

        result = run_claim_assessment(
            claim_id=claim_id,
            user_id=user.user_id,
            role=user.role,
            session_id=session_id,
            checkpointer=get_checkpointer(),
        )

        report = result.get("preliminary_report", {})

        return {
            "claim_id": result.get("claim_id"),
            "policy_status": report.get("policy_status"),
            "coverage_result": report.get("coverage_result"),
            "citations": report.get("citations", []),
            "missing_information": result.get(
                "missing_information", []
            ),
            "estimate": report.get("estimate", {}),
            "recommendation": result.get("next_route"),
            "status": result.get("status"),
            "preliminary_report": report,
            "errors": result.get("errors", []),
            "trace_id": result.get("trace_id"),
            "execution_trace": result.get(
                "execution_trace", []
            ),
            "session_id": session_id,
        }

    except PermissionError as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        ) from exc

    except KeyError as exc:
        raise HTTPException(
            status_code=404,
            detail="Session not found",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Preliminary claim assessment failed",
        ) from exc
@app.post("/claims/{claim_id}/submit-for-review")
def submit_claim_for_review(
    claim_id: str,
    session_id: str,
    user: UserContext = Depends(get_current_user),
):
    try:
        session_manager.get_session(session_id, user)

        return submit_for_review(
            claim_id=claim_id,
            user_id=user.user_id,
            role=user.role,
            session_id=session_id,
        )

    except PermissionError as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        ) from exc

    except KeyError as exc:
        raise HTTPException(
            status_code=404,
            detail="Session not found",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


@app.post("/reviews/{review_id}/decision")
def review_decision(
    review_id: str,
    request: ReviewDecisionRequest,
    user: UserContext = Depends(get_current_user),
):
    if user.role != "claims_reviewer":
        raise HTTPException(
            status_code=403,
            detail="Only claims reviewers may submit decisions",
        )

    try:
        return decide_review(
            review_id=review_id,
            reviewer_id=user.user_id,
            decision=request,
        )

    except PermissionError as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        ) from exc

    except KeyError as exc:
        raise HTTPException(
            status_code=404,
            detail="Review not found",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc


@app.get("/cases/{case_id}/audit")
def case_audit(
    case_id: str,
    user: UserContext = Depends(get_current_user),
):
    if user.role != "claims_reviewer":
        raise HTTPException(
            status_code=403,
            detail="Reviewer access required",
        )

    return get_case_audit(case_id)
