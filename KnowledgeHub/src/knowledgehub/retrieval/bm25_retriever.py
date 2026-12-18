import re

from rank_bm25 import BM25Okapi

from knowledgehub.ingestion.indexing import get_vector_store
from langchain_core.documents import Document


def tokenize(text: str):
    return re.findall(r"\b\w+\b", text.lower())


def build_bm25_index():

    vector_store = get_vector_store()

    records = vector_store._collection.get(
        include=["documents", "metadatas"]
    )

    documents = []

    for text, metadata in zip(
        records["documents"],
        records["metadatas"]
    ):
        documents.append(
            Document(
                page_content=text,
                metadata=metadata
            )
        )

    tokenized_corpus = [
        tokenize(doc.page_content)
        for doc in documents
    ]

    bm25 = BM25Okapi(tokenized_corpus)

    return bm25, documents


def bm25_retrieve(
    question: str,
    top_k: int = 8
):

    bm25, documents = build_bm25_index()

    query_tokens = tokenize(question)

    scores = bm25.get_scores(query_tokens)

    ranked_indices = sorted(
        range(len(scores)),
        key=lambda i: scores[i],
        reverse=True
    )

    return [
        documents[i]
        for i in ranked_indices[:top_k]
    ]