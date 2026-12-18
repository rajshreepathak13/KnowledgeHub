from knowledgehub.retrieval.hybrid_retriever import hybrid_retrieve


question = (
    "Does third-party-only insurance cover "
    "damage to the policyholder's own vehicle?"
)

results = hybrid_retrieve(question, top_k=8)

print("Hybrid retrieved chunks:", len(results))

for rank, doc in enumerate(results, start=1):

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
        "Source type:",
        doc.metadata.get("source_type")
    )

    print(
        "Text:",
        doc.page_content[:200]
    )


ids = [
    doc.metadata["chunk_id"]
    for doc in results
]

assert len(ids) == len(set(ids)), "Duplicate chunks found!"

print("\nHybrid retrieval test passed!")