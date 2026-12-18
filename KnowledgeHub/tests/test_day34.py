from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from knowledgehub.api.main import app
from knowledgehub.security.access_filters import (
    build_access_filter,
)
from knowledgehub.conversation.session_manager import (
    UserContext,
    SessionManager,
)
from knowledgehub.conversation.contextualizer import (
    contextualize_query,
)


client = TestClient(app)


# ---------- Access control ----------

def test_officer_access():

    result = build_access_filter(
        role="claims_officer"
    )

    allowed = result["access_level"]["$in"]

    assert "shared" in allowed
    assert "claims_officer" in allowed
    assert "claims_reviewer" not in allowed


def test_reviewer_access():

    result = build_access_filter(
        role="claims_reviewer"
    )

    allowed = result["access_level"]["$in"]

    assert "claims_reviewer" in allowed


def test_missing_role():

    with pytest.raises(PermissionError):
        build_access_filter(None)


def test_unknown_role():

    with pytest.raises(PermissionError):
        build_access_filter("unknown")


# ---------- Session isolation ----------

def test_session_isolation():

    manager = SessionManager()

    officer = UserContext(
        user_id="officer_001",
        role="claims_officer"
    )

    reviewer = UserContext(
        user_id="reviewer_001",
        role="claims_reviewer"
    )

    session_id = manager.create_session(officer)

    manager.add_message(
        session_id,
        officer,
        "user",
        "What is covered under comprehensive insurance?"
    )

    with pytest.raises(PermissionError):
        manager.get_session(session_id, reviewer)


def test_session_history():

    manager = SessionManager()

    user = UserContext(
        user_id="officer_001",
        role="claims_officer"
    )

    session_id = manager.create_session(user)

    manager.add_message(
        session_id,
        user,
        "user",
        "What about theft?"
    )

    session = manager.get_session(
        session_id,
        user
    )

    assert len(session.messages) == 1
    assert session.messages[0]["content"] == "What about theft?"


# ---------- Query contextualisation ----------

@patch(
    "knowledgehub.conversation.contextualizer.ChatGoogleGenerativeAI"
)
def test_contextualizer(mock_llm):

    mock_response = type(
        "Response",
        (),
        {
            "content": (
                "What theft coverage is provided under "
                "the comprehensive motor policy?"
            )
        }
    )()

    mock_llm.return_value.invoke.return_value = mock_response

    history = [
        {
            "role": "user",
            "content": (
                "What is covered under the comprehensive "
                "motor policy?"
            )
        }
    ]

    rewritten = contextualize_query(
        "What about theft?",
        history
    )

    assert "theft" in rewritten.lower()
    assert "comprehensive" in rewritten.lower()


# ---------- API ----------

def test_health():

    response = client.get("/health")

    assert response.status_code == 200


def test_missing_identity():

    response = client.post(
        "/knowledge/session"
    )

    assert response.status_code == 401


def test_create_session():

    response = client.post(
        "/knowledge/session",
        headers={
            "x-demo-user": "officer-demo"
        }
    )

    assert response.status_code == 200
    assert "session_id" in response.json()


@patch("knowledgehub.api.main.conversational_answer")
def test_knowledge_query(mock_answer):

    mock_answer.return_value = {
        "answer": "Theft may be covered.",
        "citations": ["POL-001"],
        "retrieved_chunks": [],
        "abstained": False,
        "rewritten_query": (
            "What theft coverage is provided under "
            "the comprehensive motor policy?"
        ),
        "applied_filters": {
            "access_level": {
                "$in": ["shared", "claims_officer"]
            }
        },
        "session_id": "mock-session"
    }

    response = client.post(
        "/knowledge/query",
        headers={
            "x-demo-user": "officer-demo"
        },
        json={
            "question": "What about theft?",
            "top_k": 8
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["abstained"] is False
    assert "POL-001" in data["citations"]
    assert "rewritten_query" in data
    assert "applied_filters" in data