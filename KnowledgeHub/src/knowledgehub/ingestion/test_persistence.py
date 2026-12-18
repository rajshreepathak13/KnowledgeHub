from knowledgehub.ingestion.indexing import get_vector_store


def test_persistence():
    # Open the existing persistent ChromaDB
    vector_store = get_vector_store()

    # Count stored chunks
    count = vector_store._collection.count()

    print("Stored chunks after restart:", count)

    assert count > 0, "ChromaDB collection is empty"

    # Retrieve chunks by source type
    source_types = [
        "policy",
        "sop",
        "historical_claim"
    ]

    for source_type in source_types:

        print(f"\nSource type: {source_type}")

        results = vector_store._collection.get(
            where={"source_type": source_type},
            include=["documents", "metadatas"],
            limit=1
        )

        if not results["ids"]:
            print("No chunks found")
            continue

        print("Chunk ID:", results["ids"][0])
        print("Text:", results["documents"][0][:300])
        print("Metadata:", results["metadatas"][0])


if __name__ == "__main__":
    test_persistence()