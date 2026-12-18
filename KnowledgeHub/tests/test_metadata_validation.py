from langchain_core.documents import Document

from knowledgehub.ingestion.metadata import validate_metadata


def test_missing_metadata_rejected():

    document = Document(
        page_content="Synthetic test policy.",
        metadata={
            "source": "POL-INVALID.pdf"
        }
    )

    valid, errors = validate_metadata([document])

    assert len(valid) == 0

    assert len(errors) == 1

    assert "POL-INVALID.pdf" in errors[0]["filename"]


def test_valid_historical_claim():

    document = Document(
        page_content="Historical claim summary.",
        metadata={
            "source": "HIST-001.pdf"
        }
    )

    valid, errors = validate_metadata([document])

    assert len(valid) == 1

    assert len(errors) == 0