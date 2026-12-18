from pathlib import Path
from knowledgehub.ingestion.loaders import load_documents

documents, errors = load_documents()

print("Total loaded chunks/pages:", len(documents))
print("Total errors:", len(errors))

sources = {doc.metadata["source"] for doc in documents}

print("Total source files:", len(sources))

for source in sorted(sources):
    print(Path(source).name)

for error in errors:
    print("ERROR:", error)