from knowledgehub.ingestion.indexing import get_vector_store
from knowledgehub.security.access_filters import build_access_filter


def dense_retrieve(
    question: str,
    top_k: int = 8,
    source_types: list[str] | None = None,
    department: str | None = None,
    version: str | None = None,
    effective_date: str | None = None,
    role: str | None = None
):
    # Deny missing or unknown roles before retrieval
    search_filter = build_access_filter(
        role=role,
        source_types=source_types,
        department=department,
        version=version,
        effective_date=effective_date
    )

    vector_store = get_vector_store()

    documents = vector_store.similarity_search(
        query=question,
        k=top_k,
        filter=search_filter
    )

    return documents