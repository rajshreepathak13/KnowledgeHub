from knowledgehub.retrieval.reranker import hybrid_rerank


question = (
    "Does third-party-only insurance cover "
    "damage to the policyholder's own vehicle?"
)

results = hybrid_rerank(
    question,
    top_k=5
)

print("\nTotal reranked chunks:", len(results))

for rank, result in enumerate(results, start=1):

    doc = result["document"]

    print(f"\nRank {rank}")

    print(
        "Document ID:",
        doc.metadata.get("document_id")
    )

    print(
        "Chunk ID:",
        doc.metadata.get("chunk_id")
    )

    print(
        "Reranker score:",
        round(result["score"], 4)
    )

    print(
        "Text:",
        doc.page_content[:200]
    )