from fastapi import (
    APIRouter,
    Header,
    HTTPException,
    Query,
)

from fastapi.responses import StreamingResponse

from knowledgehub.reliability.progress_stream import (
    stream_claim_assessment,
)


router = APIRouter(
    prefix="/api/v1/claims",
    tags=["Claim Assessment Streaming"],
)


ALLOWED_ROLES = {
    "claims_officer",
    "claims_reviewer",
}


@router.get("/{claim_id}/stream")
def stream_claim_progress(
    claim_id: str,
    session_id: str = Query(..., min_length=1),
    user_id: str = Header(..., alias="X-User-ID"),
    role: str = Header(..., alias="X-User-Role"),
):

    if not user_id.strip():
        raise HTTPException(
            status_code=401,
            detail="User identity is required.",
        )

    if role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=403,
            detail="Access denied.",
        )

    if not claim_id.strip():
        raise HTTPException(
            status_code=400,
            detail="Claim ID is required.",
        )

    return StreamingResponse(
        stream_claim_assessment(
            claim_id=claim_id,
            user_id=user_id,
            role=role,
            session_id=session_id,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )