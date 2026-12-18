from knowledgehub.ingestion.loaders import load_documents
from knowledgehub.ingestion.preprocessing import normalise_documents

documents, errors = load_documents()

cleaned_documents = normalise_documents(documents)

print("Before normalisation:", len(documents))
print("After normalisation:", len(cleaned_documents))

print("\nOriginal text:")
print(repr(documents[0].page_content[:300]))

print("\nCleaned text:")
print(repr(cleaned_documents[0].page_content[:300]))