from knowledgehub.ingestion.loaders import load_documents
from knowledgehub.ingestion.preprocessing import normalise_documents
from knowledgehub.ingestion.metadata import validate_metadata
from knowledgehub.ingestion.chunking import chunk_documents
from knowledgehub.ingestion.indexing import reindex_document


documents, loading_errors = load_documents()

cleaned = normalise_documents(documents)

valid_documents, metadata_errors = validate_metadata(cleaned)

chunks = chunk_documents(valid_documents)

if not chunks:
    raise ValueError("No valid chunks available for testing")

document_id = chunks[0].metadata["document_id"]

print("Testing document:", document_id)

store = reindex_document(document_id, chunks)

existing = store._collection.get(
    where={"document_id": document_id},
    include=[]
)

print("Chunks after reindexing:", len(existing["ids"]))