import re


def validate_citations(
    answer: str,
    documents: list
) -> list[str]:

    retrieved_ids = {
        doc.metadata.get("document_id")
        for doc in documents
    }

    cited_ids = re.findall(
        r"\b(?:POL|SOP|HIST)-\d{3}\b",
        answer
    )

    valid_citations = []

    for document_id in cited_ids:

        if (
            document_id in retrieved_ids
            and document_id not in valid_citations
        ):
            valid_citations.append(document_id)

    return valid_citations