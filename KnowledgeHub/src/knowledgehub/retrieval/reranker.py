from functools import lru_cache

from sentence_transformers import CrossEncoder

from knowledgehub.retrieval.hybrid_retriever import hybrid_retrieve


MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"


@lru_cache(maxsize=1)
def get_reranker():
    return CrossEncoder(MODEL_NAME)


def rerank_documents(
    question: str,
    documents: list,
    top_k: int = 5
):

    if not documents:
        return []

    model = get_reranker()

    pairs = [
        (question, doc.page_content)
        for doc in documents
    ]

    scores = model.predict(pairs)

    ranked_results = sorted(
        zip(documents, scores),
        key=lambda item: float(item[1]),
        reverse=True
    )

    return [
        {
            "document": doc,
            "score": float(score)
        }
        for doc, score in ranked_results[:top_k]
    ]


def hybrid_rerank(
    question: str,
    top_k: int = 5
):

    hybrid_results = hybrid_retrieve(
        question,
        top_k=8
    )

    print("\nBefore reranking:")

    for rank, doc in enumerate(hybrid_results, start=1):
        print(
            rank,
            doc.metadata.get("chunk_id")
        )

    reranked_results = rerank_documents(
        question,
        hybrid_results,
        top_k=top_k
    )

    print("\nAfter reranking:")

    for rank, result in enumerate(reranked_results, start=1):

        doc = result["document"]

        print(
            rank,
            doc.metadata.get("chunk_id"),
            "Score:",
            round(result["score"], 4)
        )

    return reranked_results