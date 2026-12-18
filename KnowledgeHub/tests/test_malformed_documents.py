from pathlib import Path
from tempfile import TemporaryDirectory

from knowledgehub.ingestion.loaders import load_documents


def test_empty_document():

    with TemporaryDirectory() as temp_dir:

        file_path = Path(temp_dir) / "empty.txt"

        file_path.write_text("", encoding="utf-8")

        documents, errors = load_documents(temp_dir)

        assert len(documents) == 0

        assert len(errors) == 1

        assert "empty.txt" in errors[0]["filename"]

        assert errors[0]["reason"]

        print("Empty document rejection passed!")


def test_unreadable_pdf():

    with TemporaryDirectory() as temp_dir:

        file_path = Path(temp_dir) / "broken.pdf"

        file_path.write_bytes(b"This is not a valid PDF")

        documents, errors = load_documents(temp_dir)

        assert len(documents) == 0

        assert len(errors) == 1

        assert "broken.pdf" in errors[0]["filename"]

        assert errors[0]["reason"]

        print("Malformed PDF rejection passed!")