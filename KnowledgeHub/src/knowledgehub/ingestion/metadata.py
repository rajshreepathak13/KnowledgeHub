import json
from pathlib import Path
from datetime import date

from langchain_core.documents import Document


REQUIRED_FIELDS = {
    "policy": [
        "document_id",
        "source_type",
        "title",
        "version",
        "department",
        "access_level"
    ],

    "sop": [
        "document_id",
        "source_type",
        "title",
        "version",
        "department",
        "access_level"
    ],

    "historical_claim": [
        "document_id",
        "source_type",
        "title",
        "created_date",
        "version",
        "department",
        "access_level"
    ]
}


OPTIONAL_DATE_FIELDS = [
    "effective_date",
    "expiry_date"
]


def load_metadata_mapping(
    metadata_path="data/metadata/document_metadata.json"
):

    with open(metadata_path, "r", encoding="utf-8") as file:
        records = json.load(file)

    mapping = {}

    for record in records:

        document_id = record["document_id"]

        if document_id in mapping:
            raise ValueError(
                f"Duplicate document ID: {document_id}"
            )

        mapping[document_id] = record

    return mapping


def validate_metadata(
    documents: list[Document],
) -> tuple[list[Document], list[dict]]:

    mapping = load_metadata_mapping()

    valid_documents = []
    errors = []

    for doc in documents:

        source = Path(doc.metadata.get("source", ""))

        document_id = source.name.split("_")[0].split(".")[0]

        if document_id not in mapping:
            errors.append({
                "filename": str(source),
                "reason": "Document ID not found in metadata mapping"
            })
            continue

        metadata = mapping[document_id].copy()

        source_type = metadata.get("source_type")

        required = REQUIRED_FIELDS.get(source_type)

        if required is None:
            errors.append({
                "filename": str(source),
                "reason": f"Unknown source type: {source_type}"
            })
            continue

        # Check required metadata
        missing = [
            field
            for field in required
            if (
                metadata.get(field) is None
                or not str(metadata[field]).strip()
            )
        ]

        if missing:
            errors.append({
                "filename": str(source),
                "reason": f"Missing metadata: {missing}"
            })
            continue

        # Validate historical claim creation date
        if source_type == "historical_claim":

            try:
                date.fromisoformat(
                    str(metadata["created_date"])
                )

            except (ValueError, TypeError):

                errors.append({
                    "filename": str(source),
                    "reason": "Invalid created_date"
                })
                continue

        # Validate optional dates only when provided
        invalid_date = None

        for field in OPTIONAL_DATE_FIELDS:

            value = metadata.get(field)

            if value is None or str(value).strip() == "":
                continue

            try:
                date.fromisoformat(str(value))

            except (ValueError, TypeError):
                invalid_date = field
                break

        if invalid_date:
            errors.append({
                "filename": str(source),
                "reason": f"Invalid date: {invalid_date}"
            })
            continue

        # Preserve loader metadata and JSON metadata
        final_metadata = doc.metadata.copy()
        final_metadata.update(metadata)

        final_metadata["source"] = str(source)

        # Remove null values before ChromaDB indexing
        final_metadata = {
            key: value
            for key, value in final_metadata.items()
            if value is not None
        }

        valid_documents.append(
            Document(
                page_content=doc.page_content,
                metadata=final_metadata
            )
        )

    return valid_documents, errors