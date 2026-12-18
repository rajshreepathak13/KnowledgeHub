from pathlib import Path
from langchain_core.documents import Document
from langchain_community.document_loaders import (
    PyPDFLoader,
    Docx2txtLoader,
    TextLoader,
)


def load_documents(data_dir: str = "data/raw") -> tuple[list[Document], list[dict]]:
    documents = []
    errors = []

    root = Path(data_dir)

    if not root.is_dir():
        raise FileNotFoundError(f"Data directory not found: {root}")

    loaders = {
        ".pdf": PyPDFLoader,
        ".docx": Docx2txtLoader,
        ".txt": TextLoader,
        ".md": TextLoader,
    }

    for file_path in sorted(root.rglob("*")):
        if not file_path.is_file():
            continue

        if file_path.suffix.lower() not in loaders:
            continue

        try:
            loader_class = loaders[file_path.suffix.lower()] #Selects the appropriate loader based on the file extension

            if file_path.suffix.lower() in {".txt", ".md"}:
                loader = loader_class(str(file_path), encoding="utf-8") #Creates a loader for the file
            else:
                loader = loader_class(str(file_path))

            loaded_docs = loader.load() #converts document into langchain document object,loader.load() automatically creates the Document objects for you.

            if not loaded_docs or all(
                not doc.page_content.strip() for doc in loaded_docs
            ):
                raise ValueError("Document contains no readable text")

            for doc in loaded_docs:
                doc.metadata["source"] = str(file_path)

                if file_path.parent.name == "policies":
                    doc.metadata["source_type"] = "policy"
                elif file_path.parent.name == "sops":
                    doc.metadata["source_type"] = "sop"
                elif file_path.parent.name == "historical_claims":
                    doc.metadata["source_type"] = "historical_claim"

                documents.append(doc)

        except Exception as exc:
            errors.append({
                "filename": str(file_path),
                "reason": str(exc),
            })

    return documents, errors