import hashlib
import json
import sqlite3

from datetime import datetime, timezone
from uuid import uuid4

from knowledgehub.reviews.review_store import (
    get_connection,
    get_review,
    initialize_review_store,
)


def generate_request_hash(payload: dict) -> str:

    serialized = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def initialize_idempotency_store():

    initialize_review_store()

    with get_connection() as connection:

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS review_idempotency (
                user_id TEXT NOT NULL,
                idempotency_key TEXT NOT NULL,
                request_hash TEXT NOT NULL,
                review_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (user_id, idempotency_key)
            )
            """
        )


def create_idempotent_review(
    idempotency_key: str,
    claim_id: str,
    user_id: str,
    session_id: str,
    preliminary_recommendation: str,
    rationale: str,
    evidence_references: list[dict],
):

    if not isinstance(idempotency_key, str):
        raise ValueError("Invalid idempotency key")

    idempotency_key = idempotency_key.strip()

    if not idempotency_key:
        raise ValueError("Idempotency key is required")

    if len(idempotency_key) > 128:
        raise ValueError("Idempotency key is too long")

    if not user_id or not user_id.strip():
        raise PermissionError("User identity required")

    initialize_idempotency_store()

    payload = {
        "claim_id": claim_id,
        "user_id": user_id,
        "session_id": session_id,
        "preliminary_recommendation": preliminary_recommendation,
        "rationale": rationale,
        "evidence_references": evidence_references,
    }

    request_hash = generate_request_hash(payload)

    with get_connection() as connection:

        connection.execute("BEGIN IMMEDIATE")

        existing = connection.execute(
            """
            SELECT review_id, request_hash
            FROM review_idempotency
            WHERE user_id = ?
              AND idempotency_key = ?
            """,
            (user_id, idempotency_key),
        ).fetchone()

        if existing is not None:

            if existing["request_hash"] != request_hash:
                raise ValueError(
                    "Idempotency key already used "
                    "for a different request"
                )

            review_id = existing["review_id"]

        else:

            review_id = str(uuid4())

            timestamp = datetime.now(
                timezone.utc
            ).isoformat()

            connection.execute(
                """
                INSERT INTO reviews (
                    review_id,
                    claim_id,
                    user_id,
                    session_id,
                    original_recommendation,
                    current_recommendation,
                    rationale,
                    evidence_references,
                    status,
                    human_decision,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    review_id,
                    claim_id,
                    user_id,
                    session_id,
                    preliminary_recommendation,
                    preliminary_recommendation,
                    rationale,
                    json.dumps(evidence_references),
                    "awaiting_human_review",
                    None,
                    timestamp,
                    timestamp,
                ),
            )

            connection.execute(
                """
                INSERT INTO review_audit (
                    audit_id,
                    review_id,
                    claim_id,
                    reviewer_id,
                    old_status,
                    new_status,
                    decision,
                    reason,
                    timestamp
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid4()),
                    review_id,
                    claim_id,
                    None,
                    None,
                    "awaiting_human_review",
                    "created",
                    rationale,
                    timestamp,
                ),
            )

            connection.execute(
                """
                INSERT INTO review_idempotency (
                    user_id,
                    idempotency_key,
                    request_hash,
                    review_id,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    idempotency_key,
                    request_hash,
                    review_id,
                    timestamp,
                ),
            )

    return get_review(review_id)