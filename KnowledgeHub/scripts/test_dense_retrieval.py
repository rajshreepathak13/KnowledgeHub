from knowledgehub.retrieval.dense_retriever import dense_retrieve

question = (
    "Does third-party-only insurance cover "
    "damage to the policyholder's own vehicle?"
)

results = dense_retrieve(question)

print("Retrieved chunks:", len(results))

for i, doc in enumerate(results, start=1):
    print(f"\nResult {i}")
    print("Document ID:", doc.metadata.get("document_id"))
    print("Source type:", doc.metadata.get("source_type"))
    print("Chunk ID:", doc.metadata.get("chunk_id"))
    print("Text:", doc.page_content[:300])