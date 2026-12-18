import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings
import logging

from knowledgehub.observability.callbacks import ExecutionTracker
logger = logging.getLogger("knowledgehub.ingestion")


COLLECTION_NAME = "knowledgehub_claims"
DB_PATH = "storage/chroma_db"


def get_vector_store():
    load_dotenv()

    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        raise ValueError("GOOGLE_API_KEY missing from .env")

    embeddings = GoogleGenerativeAIEmbeddings(
        model="models/gemini-embedding-001",
        google_api_key=api_key
    )

    vector_store = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=DB_PATH
    )

    return vector_store


def index_documents(chunks):

    tracker = ExecutionTracker()
    tracker.on_start("document_indexing")

    try:
        vector_store = get_vector_store()

        if not chunks:
            logger.info("No chunks provided for indexing")

            tracker.on_success("document_indexing")

            return vector_store

        ids = [
            chunk.metadata["chunk_id"]
            for chunk in chunks
        ]

        if len(ids) != len(set(ids)):
            raise ValueError(
                "Duplicate chunk IDs found in input"
            )

        existing = vector_store._collection.get(
            include=[]
        )

        existing_ids = set(existing["ids"])

        new_chunks = [
            chunk
            for chunk in chunks
            if chunk.metadata["chunk_id"] not in existing_ids
        ]

        new_ids = [
            chunk.metadata["chunk_id"]
            for chunk in new_chunks
        ]

        if new_chunks:
            vector_store.add_documents(
                documents=new_chunks,
                ids=new_ids
            )

        logger.info(
            "Indexing completed | Existing=%d | Added=%d",
            len(existing_ids),
            len(new_chunks)
        )

        tracker.on_success("document_indexing")

        return vector_store

    except Exception as exc:

        tracker.on_error(
            "document_indexing",
            exc
        )

        raise
def reindex_document(document_id, chunks):

    tracker = ExecutionTracker()
    tracker.on_start("document_reindexing")

    try:
        vector_store = get_vector_store()

        document_chunks = [
            chunk
            for chunk in chunks
            if chunk.metadata.get("document_id") == document_id
        ]

        if not document_chunks:
            raise ValueError(
                f"No chunks found for document: {document_id}"
            )

        new_ids = [
            chunk.metadata["chunk_id"]
            for chunk in document_chunks
        ]

        if len(new_ids) != len(set(new_ids)):
            raise ValueError("Duplicate chunk IDs")

        existing = vector_store._collection.get(
            where={"document_id": document_id},
            include=[]
        )

        old_ids = existing["ids"]

        if old_ids:
            vector_store.delete(ids=old_ids)

        vector_store.add_documents(
            documents=document_chunks,
            ids=new_ids
        )

        logger.info(
            "Document reindexed | Document=%s | Removed=%d | Added=%d",
            document_id,
            len(old_ids),
            len(new_ids)
        )

        tracker.on_success("document_reindexing")

        return vector_store

    except Exception as exc:

        tracker.on_error(
            "document_reindexing",
            exc
        )

        raise