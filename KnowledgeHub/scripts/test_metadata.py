from knowledgehub.ingestion.loaders import load_documents
from knowledgehub.ingestion.preprocessing import normalise_documents
from knowledgehub.ingestion.metadata import validate_metadata

documents, loading_errors = load_documents()

cleaned_documents = normalise_documents(documents)

valid_documents, metadata_errors = validate_metadata(cleaned_documents)

print("Loaded documents:", len(documents))
print("Valid documents:", len(valid_documents))
print("Metadata errors:", len(metadata_errors))

for error in metadata_errors:
    print(error)