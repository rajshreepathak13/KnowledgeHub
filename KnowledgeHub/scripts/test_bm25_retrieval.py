from knowledgehub.retrieval.bm25_retriever import bm25_retrieve


question = (
    "Does third-party-only insurance cover "
    "damage to the policyholder's own vehicle?"
)

results = bm25_retrieve(question)

print("BM25 retrieved chunks:", len(results))

for i, doc in enumerate(results, start=1):

    print(f"\nResult {i}")
    print("Document ID:", doc.metadata.get("document_id"))
    print("Chunk ID:", doc.metadata.get("chunk_id"))
    print("Text:", doc.page_content[:200])