import json
from pathlib import Path
from statistics import mean

from knowledgehub.retrieval.dense_retriever import dense_retrieve
from knowledgehub.retrieval.bm25_retriever import bm25_retrieve
from knowledgehub.retrieval.hybrid_retriever import hybrid_retrieve

from knowledgehub.evaluation.retrieval_metrics import (
    recall_at_k,
    reciprocal_rank,
)


def get_document_ids(documents):
    return [
        doc.metadata.get("document_id")
        for doc in documents
    ]


def evaluate():

    dataset_path = Path(
        "data/evaluation/golden_questions.json"
    )

    with open(dataset_path, encoding="utf-8") as file:
        questions = json.load(file)

    results = {
        "dense": [],
        "bm25": [],
        "hybrid": [],
    }

    for item in questions:

        if not item["answerable"]:
            continue

        question = item["question"]
        expected_ids = item["expected_document_ids"]

        print(f"\nEvaluating {item['id']}: {question}")

        dense_docs = dense_retrieve(
            question,
            top_k=8
        )

        bm25_docs = bm25_retrieve(
            question,
            top_k=8
        )

        hybrid_docs = hybrid_retrieve(
            question,
            top_k=8
        )

        configurations = {
            "dense": dense_docs,
            "bm25": bm25_docs,
            "hybrid": hybrid_docs,
        }

        for name, docs in configurations.items():

            retrieved_ids = get_document_ids(docs)

            recall = recall_at_k(
                retrieved_ids,
                expected_ids,
                k=5
            )

            mrr = reciprocal_rank(
                retrieved_ids[:5],
                expected_ids
            )

            results[name].append({
                "recall": recall,
                "mrr": mrr
            })

    print("\nFINAL RETRIEVAL EVALUATION")

    for name, scores in results.items():

        avg_recall = mean(
            score["recall"]
            for score in scores
        )

        avg_mrr = mean(
            score["mrr"]
            for score in scores
        )

        print(f"\n{name}")
        print("Recall@5:", round(avg_recall, 4))
        print("MRR@5:", round(avg_mrr, 4))


if __name__ == "__main__":
    evaluate()