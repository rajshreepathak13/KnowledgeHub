from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


def chunk_documents(
    documents: list[Document],
    chunk_size: int = 500,
    chunk_overlap: int = 100
) -> list[Document]:

    if chunk_size <= 0 or not 0 <= chunk_overlap < chunk_size:
        raise ValueError("Invalid chunk size or overlap")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap
    )

    chunks = []
    chunk_counters = {}

    for doc in documents:
        document_id = doc.metadata.get("document_id")

        if not document_id:
            raise ValueError("Document ID missing")

        split_chunks = splitter.split_documents([doc])

        for chunk in split_chunks:
            index = chunk_counters.get(document_id, 0)

            chunk.metadata["chunk_index"] = index
            chunk.metadata["chunk_id"] = (
                f"{document_id}-chunk-{index}"
            )

            chunks.append(chunk)

            chunk_counters[document_id] = index + 1

    return chunks