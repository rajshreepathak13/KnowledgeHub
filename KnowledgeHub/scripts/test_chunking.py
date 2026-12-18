from knowledgehub.ingestion.loaders import load_documents
from knowledgehub.ingestion.preprocessing import normalise_documents
from knowledgehub.ingestion.metadata import validate_metadata
from knowledgehub.ingestion.chunking import chunk_documents


documents, loading_errors = load_documents()

cleaned_documents = normalise_documents(documents)

valid_documents, metadata_errors = validate_metadata(
    cleaned_documents
)

chunks = chunk_documents(valid_documents)

print("Valid documents:", len(valid_documents))
print("Total chunks:", len(chunks))

print("\nFirst 10 chunk IDs:")

for chunk in chunks[:10]:
    print(chunk.metadata["chunk_id"])

ids = [chunk.metadata["chunk_id"] for chunk in chunks]

assert len(ids) == len(set(ids)), "Duplicate chunk IDs found!"

print("\nAll chunk IDs are unique!")
