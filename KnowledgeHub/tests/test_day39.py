import asyncio
import json
import time

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from langchain_core.documents import Document

from knowledgehub.reliability.retry_policy import (
    execute_with_retry,
    MAX_ATTEMPTS,
)

from knowledgehub.reliability.timeouts import (
    TIMEOUTS,
    get_timeout,
)

from knowledgehub.reliability.integration import (
    execute_reliable_operation,
    execute_reliable_async,
    reliable_gemini_answer,
)

from knowledgehub.reliability.gemini_fallback import (
    prepare_authorized_evidence,
)

from knowledgehub.reliability.idempotency import (
    generate_request_hash,
)

from knowledgehub.reliability.progress_stream import (
    create_progress_event,
    format_sse,
    stream_claim_assessment,
)

from knowledgehub.adk_poc.comparison import (
    generate_comparison_report,
    get_recommendation,
)

from knowledgehub.adk_poc.agent import (
    root_agent,
)


# ---------------------------------------------------------
# RETRY TESTS
# ---------------------------------------------------------


def test_transient_retry_recovers():

    attempts = {"count": 0}

    def unstable_operation():

        attempts["count"] += 1

        if attempts["count"] < 3:
            raise ConnectionError(
                "Temporary connection failure"
            )

        return "success"

    result = execute_with_retry(
        unstable_operation
    )

    assert result == "success"
    assert attempts["count"] == MAX_ATTEMPTS


def test_retry_exhaustion():

    attempts = {"count": 0}

    def failing_operation():

        attempts["count"] += 1

        raise ConnectionError(
            "Persistent connection failure"
        )

    with pytest.raises(ConnectionError):

        execute_with_retry(
            failing_operation
        )

    assert attempts["count"] == MAX_ATTEMPTS


def test_non_transient_error_not_retried():

    attempts = {"count": 0}

    def invalid_operation():

        attempts["count"] += 1

        raise ValueError(
            "Invalid request"
        )

    with pytest.raises(ValueError):

        execute_with_retry(
            invalid_operation
        )

    assert attempts["count"] == 1


# ---------------------------------------------------------
# TIMEOUT TESTS
# ---------------------------------------------------------


def test_timeout_configuration():

    assert TIMEOUTS.gemini_generation > 0
    assert TIMEOUTS.embeddings > 0
    assert TIMEOUTS.mcp_tool_call > 0
    assert TIMEOUTS.database_operation > 0

    assert (
        get_timeout("gemini_generation")
        == TIMEOUTS.gemini_generation
    )


def test_unknown_timeout_operation():

    with pytest.raises(ValueError):

        get_timeout(
            "unknown_operation"
        )


def test_sync_timeout():

    def slow_operation():

        time.sleep(0.2)

        return "completed"

    with patch(
        "knowledgehub.reliability.integration.get_timeout",
        return_value=0.01,
    ):

        with pytest.raises(TimeoutError):

            execute_reliable_operation(
                slow_operation,
                "database_operation",
            )


@pytest.mark.asyncio
async def test_async_timeout():

    async def slow_operation():

        await asyncio.sleep(0.2)

        return "completed"

    with patch(
        "knowledgehub.reliability.integration.get_timeout",
        return_value=0.01,
    ):

        with pytest.raises(asyncio.TimeoutError):

            await execute_reliable_async(
                slow_operation,
                "mcp_tool_call",
            )


@pytest.mark.asyncio
async def test_async_transient_recovery():

    attempts = {"count": 0}

    async def unstable_operation():

        attempts["count"] += 1

        if attempts["count"] == 1:
            raise ConnectionError(
                "Temporary MCP failure"
            )

        return {
            "ok": True
        }

    result = await execute_reliable_async(
        unstable_operation,
        "mcp_tool_call",
    )

    assert result["ok"] is True
    assert attempts["count"] == 2


# ---------------------------------------------------------
# IDEMPOTENCY TESTS
# ---------------------------------------------------------


def test_idempotency_hash_is_deterministic():

    payload_a = {
        "claim_id": "CLM-1004",
        "user_id": "officer-1",
    }

    payload_b = {
        "user_id": "officer-1",
        "claim_id": "CLM-1004",
    }

    assert (
        generate_request_hash(payload_a)
        == generate_request_hash(payload_b)
    )


def test_idempotency_hash_changes_with_payload():

    payload_a = {
        "claim_id": "CLM-1004",
    }

    payload_b = {
        "claim_id": "CLM-1005",
    }

    assert (
        generate_request_hash(payload_a)
        != generate_request_hash(payload_b)
    )


# ---------------------------------------------------------
# GEMINI FALLBACK TESTS
# ---------------------------------------------------------


@pytest.fixture
def authorized_documents():

    return [
        Document(
            page_content=(
                "Surveyor inspection is required "
                "before repair authorization."
            ),
            metadata={
                "document_id": "SOP-001",
                "chunk_id": "SOP-001-0",
                "page": 2,
                "source_type": "sop",
            },
        )
    ]


def test_authorized_evidence_citations(
    authorized_documents,
):

    evidence, citations = prepare_authorized_evidence(
        authorized_documents
    )

    assert len(evidence) == 1
    assert len(citations) == 1

    assert (
        citations[0]["document_id"]
        == "SOP-001"
    )

    assert citations[0]["page"] == 2


def test_gemini_fallback_preserves_citations(
    authorized_documents,
):

    with patch(
        "knowledgehub.reliability.gemini_fallback."
        "ChatGoogleGenerativeAI"
    ) as mock_llm:

        mock_llm.side_effect = ConnectionError(
            "Gemini unavailable"
        )

        result = reliable_gemini_answer(
            question=(
                "What is required before repairs?"
            ),
            authorized_documents=authorized_documents,
        )

    assert result["fallback_used"] is True

    assert result["generation_available"] is False

    assert result["status"] == "generation_unavailable"

    assert len(result["citations"]) == 1

    assert (
        result["citations"][0]["document_id"]
        == "SOP-001"
    )


def test_gemini_insufficient_evidence():

    result = reliable_gemini_answer(
        question="Is the claim covered?",
        authorized_documents=[],
    )

    assert result["status"] == "insufficient_evidence"

    assert result["citations"] == []

    assert result["fallback_used"] is False


# ---------------------------------------------------------
# STREAMING TESTS
# ---------------------------------------------------------


def test_progress_event_structure():

    event = create_progress_event(
        event_type="claim_loaded",
        claim_id="CLM-1004",
        execution_id="test-execution",
    )

    assert event["event"] == "claim_loaded"

    assert event["claim_id"] == "CLM-1004"

    assert event["execution_id"] == "test-execution"

    assert "timestamp" in event


def test_invalid_progress_event():

    with pytest.raises(ValueError):

        create_progress_event(
            event_type="unknown_event",
            claim_id="CLM-1004",
            execution_id="test-execution",
        )


def test_sse_format():

    event = create_progress_event(
        event_type="completed",
        claim_id="CLM-1004",
        execution_id="test-execution",
    )

    formatted = format_sse(event)

    assert formatted.startswith(
        "event: completed\n"
    )

    assert "data:" in formatted

    assert formatted.endswith("\n\n")


def test_stream_missing_claim_id():

    events = list(
        stream_claim_assessment(
            claim_id="",
            user_id="officer-1",
            role="claims_officer",
            session_id="session-1",
        )
    )

    assert len(events) == 1

    assert "event: failed" in events[0]


def test_stream_access_denied():

    events = list(
        stream_claim_assessment(
            claim_id="CLM-1004",
            user_id="officer-1",
            role="unknown_role",
            session_id="session-1",
        )
    )

    assert len(events) == 1

    assert "Access denied" in events[0]


def test_stream_safe_events():

    mock_graph = MagicMock()

    mock_graph.stream.return_value = iter([
        {
            "load_claim": {
                "status": "running",
                "claim": {
                    "claim_id": "CLM-1004",
                },
            }
        },
        {
            "check_policy": {
                "status": "running",
                "policy_result": {},
            }
        },
        {
            "route_assessment": {
                "status": "ready_for_human_review",
            }
        },
    ])

    with patch(
        "knowledgehub.reliability.progress_stream."
        "build_claim_graph",
        return_value=mock_graph,
    ):

        events = list(
            stream_claim_assessment(
                claim_id="CLM-1004",
                user_id="officer-1",
                role="claims_officer",
                session_id="session-1",
            )
        )

    assert any(
        "event: claim_loaded" in event
        for event in events
    )

    assert any(
        "event: policy_checked" in event
        for event in events
    )

    assert any(
        "event: completed" in event
        for event in events
    )

    serialized = "".join(events)

    assert "policy_number" not in serialized
    assert "repair_cost" not in serialized


# ---------------------------------------------------------
# GOOGLE ADK TESTS
# ---------------------------------------------------------


def test_adk_agent_configuration():

    assert (
        root_agent.name
        == "knowledgehub_claim_researcher"
    )

    assert len(root_agent.tools) == 2


def test_framework_comparison():

    report = generate_comparison_report()

    assert report["project"] == "KnowledgeHub"

    assert len(report["comparison"]) >= 5

    assert (
        report["recommendation"]["recommended_framework"]
        == "LangGraph"
    )


def test_framework_recommendation():

    recommendation = get_recommendation()

    assert recommendation["migration_required"] is False

    assert recommendation["recommended_framework"] == "LangGraph"