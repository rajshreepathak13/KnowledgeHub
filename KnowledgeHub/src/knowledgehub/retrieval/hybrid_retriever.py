from collections import defaultdict

from langchain_core.documents import Document

from knowledgehub.retrieval.dense_retriever import dense_retrieve
from knowledgehub.retrieval.bm25_retriever import bm25_retrieve


def reciprocal_rank_fusion(
    result_lists: list[list[Document]],
    k: int = 60,
    top_k: int = 8
) -> list[Document]:

    scores = defaultdict(float)
    document_map = {}

    for results in result_lists:

        for rank, doc in enumerate(results, start=1):

            chunk_id = doc.metadata.get("chunk_id")

            if not chunk_id:
                raise ValueError("Missing chunk_id in retrieved document")

            scores[chunk_id] += 1 / (k + rank)

            document_map[chunk_id] = doc

    ranked_ids = sorted(
        scores,
        key=lambda chunk_id: (-scores[chunk_id], chunk_id)
    )

    return [
        document_map[chunk_id]
        for chunk_id in ranked_ids[:top_k]
    ]


def hybrid_retrieve(
    question: str,
    top_k: int = 8
) -> list[Document]:

    dense_results = dense_retrieve(
        question,
        top_k=8
    )

    bm25_results = bm25_retrieve(
        question,
        top_k=8
    )

    fused_results = reciprocal_rank_fusion(
        result_lists=[dense_results, bm25_results],
        k=60,
        top_k=top_k
    )

    return fused_results