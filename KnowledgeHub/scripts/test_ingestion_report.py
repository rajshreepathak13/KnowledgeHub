from pprint import pprint

from knowledgehub.ingestion.loaders import load_documents
from knowledgehub.ingestion.preprocessing import normalise_documents
from knowledgehub.ingestion.metadata import validate_metadata
from knowledgehub.ingestion.reporting import get_ingestion_report


documents, loading_errors = load_documents()

cleaned = normalise_documents(documents)

valid_documents, metadata_errors = validate_metadata(cleaned)

report = get_ingestion_report(
    loading_errors=loading_errors,
    metadata_errors=metadata_errors
)

pprint(report)