from collections import Counter
from knowledgehub.ingestion.indexing import get_vector_store


from collections import Counter
from datetime import datetime, timezone

from knowledgehub.ingestion.indexing import get_vector_store
from knowledgehub.observability.callbacks import ExecutionTracker


def get_ingestion_report(
    loading_errors=None,
    metadata_errors=None
):

    tracker = ExecutionTracker()
    tracker.on_start("ingestion_reporting")

    try:
        vector_store = get_vector_store()

        records = vector_store._collection.get(
            include=["metadatas"]
        )

        metadata_list = records["metadatas"] or []

        source_counts = Counter()
        document_ids = set()

        for metadata in metadata_list:

            if not metadata:
                continue

            source_type = metadata.get(
                "source_type",
                "unknown"
            )

            source_counts[source_type] += 1

            document_id = metadata.get("document_id")

            if document_id:
                document_ids.add(document_id)

        loading_errors = loading_errors or []
        metadata_errors = metadata_errors or []

        report = {
            "trace_id": tracker.trace_id,
            "generated_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "total_chunks": len(records["ids"]),
            "total_documents": len(document_ids),
            "chunks_by_source_type": dict(source_counts),
            "loading_errors": loading_errors,
            "metadata_errors": metadata_errors,
            "total_errors": (
                len(loading_errors)
                + len(metadata_errors)
            ),
            "status": (
                "completed_with_errors"
                if loading_errors or metadata_errors
                else "completed"
            )
        }

        tracker.on_success("ingestion_reporting")

        return report

    except Exception as exc:

        tracker.on_error(
            "ingestion_reporting",
            exc
        )

        raise