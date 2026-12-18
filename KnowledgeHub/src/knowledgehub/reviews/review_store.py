import json
import sqlite3

from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4

from knowledgehub.reviews.review_models import (
    ReviewRecord,
    ReviewDecisionRequest,
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DB_PATH = (
    PROJECT_ROOT
    / "storage"
    / "reviews"
    / "review_records.sqlite"
)

_lock = RLock()


def get_connection():

    DB_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = sqlite3.connect(
        str(DB_PATH),
        timeout=20
    )

    connection.row_factory = sqlite3.Row

    return connection


def initialize_review_store():

    with _lock:
        with get_connection() as connection:

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS reviews (
                    review_id TEXT PRIMARY KEY,
                    claim_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    original_recommendation TEXT NOT NULL,
                    current_recommendation TEXT NOT NULL,
                    rationale TEXT NOT NULL,
                    evidence_references TEXT NOT NULL,
                    status TEXT NOT NULL,
                    human_decision TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS review_audit (
                    audit_id TEXT PRIMARY KEY,
                    review_id TEXT NOT NULL,
                    claim_id TEXT NOT NULL,
                    reviewer_id TEXT,
                    old_status TEXT,
                    new_status TEXT,
                    decision TEXT,
                    reason TEXT,
                    timestamp TEXT NOT NULL
                )
                """
            )


def create_review_request(
    claim_id: str,
    user_id: str,
    session_id: str,
    preliminary_recommendation: str,
    rationale: str,
    evidence_references: list[dict],
):

    initialize_review_store()

    review_id = str(uuid4())

    now = datetime.now(timezone.utc).isoformat()

    record = ReviewRecord(
        review_id=review_id,
        claim_id=claim_id,
        user_id=user_id,
        session_id=session_id,
        original_recommendation=preliminary_recommendation,
        current_recommendation=preliminary_recommendation,
        rationale=rationale,
        evidence_references=evidence_references,
    )

    with _lock:
        with get_connection() as connection:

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
                    now,
                    now,
                )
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
                    now,
                )
            )

    return record


def get_review(review_id: str):

    initialize_review_store()

    with get_connection() as connection:

        row = connection.execute(
            """
            SELECT *
            FROM reviews
            WHERE review_id = ?
            """,
            (review_id,)
        ).fetchone()

    if row is None:
        raise KeyError("Review not found")

    return ReviewRecord(
        review_id=row["review_id"],
        claim_id=row["claim_id"],
        user_id=row["user_id"],
        session_id=row["session_id"],
        original_recommendation=row["original_recommendation"],
        current_recommendation=row["current_recommendation"],
        rationale=row["rationale"],
        evidence_references=json.loads(
            row["evidence_references"]
        ),
        status=row["status"],
        human_decision=(
            json.loads(row["human_decision"])
            if row["human_decision"]
            else None
        ),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def submit_review_decision(
    review_id: str,
    reviewer_id: str,
    decision: ReviewDecisionRequest,
):

    initialize_review_store()

    with _lock:

        record = get_review(review_id)

        if record.status != "awaiting_human_review":
            raise ValueError(
                "Review is not awaiting a decision"
            )

        old_status = record.status

        if decision.decision == "approve":

            new_status = "review_completed"

            new_recommendation = (
                record.current_recommendation
            )

        elif decision.decision == "override":

            new_status = "review_completed"

            new_recommendation = (
                decision.new_recommendation
            )

        else:

            new_status = "needs_information"

            new_recommendation = (
                record.current_recommendation
            )

        now = datetime.now(timezone.utc).isoformat()

        human_decision = {
            "reviewer_id": reviewer_id,
            "decision": decision.decision,
            "reason": decision.reason,
            "new_recommendation": new_recommendation,
            "missing_information": decision.missing_information,
            "timestamp": now,
        }

        with get_connection() as connection:

            connection.execute(
                """
                UPDATE reviews
                SET current_recommendation = ?,
                    status = ?,
                    human_decision = ?,
                    updated_at = ?
                WHERE review_id = ?
                """,
                (
                    new_recommendation,
                    new_status,
                    json.dumps(human_decision),
                    now,
                    review_id,
                )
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
                    record.claim_id,
                    reviewer_id,
                    old_status,
                    new_status,
                    decision.decision,
                    decision.reason,
                    now,
                )
            )

    return get_review(review_id)
