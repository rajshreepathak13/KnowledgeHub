import re
import unicodedata

from langchain_core.documents import Document


def normalise_text(text: str) -> str:
    # Standardise Unicode characters
    text = unicodedata.normalize("NFKC", text)

    # Remove null characters
    text = text.replace("\x00", "")

    # Normalise line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Replace repeated spaces and tabs
    text = re.sub(r"[ \t]+", " ", text)

    # Remove spaces around newlines
    text = re.sub(r" *\n *", "\n", text)

    # Reduce excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def normalise_documents(
    documents: list[Document],
) -> list[Document]:

    normalised_docs = []

    for doc in documents:
        cleaned_text = normalise_text(doc.page_content)

        if not cleaned_text:
            continue

        normalised_docs.append(
            Document(
                page_content=cleaned_text,
                metadata=doc.metadata.copy()
            )
        )

    return normalised_docs