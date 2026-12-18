from knowledgehub.ingestion.loaders import load_documents
from knowledgehub.ingestion.preprocessing import normalise_documents
from knowledgehub.ingestion.metadata import validate_metadata
from knowledgehub.ingestion.chunking import chunk_documents
from knowledgehub.ingestion.indexing import index_documents


documents, loading_errors = load_documents()

cleaned_documents = normalise_documents(documents)

valid_documents, metadata_errors = validate_metadata(
    cleaned_documents
)

chunks = chunk_documents(valid_documents)

print("Valid documents:", len(valid_documents))
print("Chunks to index:", len(chunks))
print("Metadata errors:", len(metadata_errors))

vector_store = index_documents(chunks)

print("Stored chunks:", vector_store._collection.count())
print("\nMETADATA ERRORS:")

for error in metadata_errors:
    print(error["filename"])
    print(error["reason"])
    print()