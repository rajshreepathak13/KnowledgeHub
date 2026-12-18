from langchain_core.documents import Document

from knowledgehub.ingestion.chunking import chunk_documents


def test_unique_chunk_ids():

    documents = [
        Document(
            page_content="Motor insurance coverage. " * 100,
            metadata={
                "document_id": "POL-TEST",
                "source_type": "policy"
            }
        )
    ]

    chunks = chunk_documents(documents)

    ids = [
        chunk.metadata["chunk_id"]
        for chunk in chunks
    ]

    assert len(chunks) > 1

    assert len(ids) == len(set(ids))

    assert ids[0] == "POL-TEST-chunk-0"


def test_metadata_preserved():

    document = Document(
        page_content="Accidental damage coverage.",
        metadata={
            "document_id": "POL-TEST",
            "source_type": "policy",
            "title": "Test Policy"
        }
    )

    chunks = chunk_documents([document])

    for chunk in chunks:

        assert chunk.metadata["document_id"] == "POL-TEST"

        assert chunk.metadata["source_type"] == "policy"

        assert chunk.metadata["title"] == "Test Policy"