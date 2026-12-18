from knowledgehub.reviews.review_store import (
    get_connection,
    initialize_review_store,
)


def get_case_audit(case_id: str):

    initialize_review_store()

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                audit_id,
                review_id,
                claim_id,
                reviewer_id,
                old_status,
                new_status,
                decision,
                reason,
                timestamp
            FROM review_audit
            WHERE claim_id = ?
            ORDER BY timestamp ASC
            """,
            (case_id,)
        ).fetchall()

    return {
        "case_id": case_id,
        "events": [
            dict(row)
            for row in rows
        ],
        "total_events": len(rows),
    }