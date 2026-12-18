from knowledgehub.ingestion.loaders import load_documents
from knowledgehub.ingestion.preprocessing import normalise_documents
from knowledgehub.ingestion.metadata import validate_metadata
from knowledgehub.ingestion.chunking import chunk_documents
from knowledgehub.ingestion.indexing import index_documents


documents, errors = load_documents()

cleaned = normalise_documents(documents)

valid_documents, metadata_errors = validate_metadata(cleaned)

chunks = chunk_documents(valid_documents)

print("Chunks generated:", len(chunks))

# First ingestion
store = index_documents(chunks)

count_before = store._collection.count()

# Second ingestion
store = index_documents(chunks)

count_after = store._collection.count()

print("Count before:", count_before)
print("Count after:", count_after)

assert count_before == count_after, (
    "Duplicate chunks were created!"
)

print("Re-ingestion test passed!")