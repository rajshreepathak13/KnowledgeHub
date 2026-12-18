import re

from langchain_google_genai import ChatGoogleGenerativeAI

from knowledgehub.retrieval.dense_retriever import dense_retrieve
from knowledgehub.rag.citations import validate_citations


def answer_question(
    question: str,
    top_k: int = 8,
    source_types: list[str] | None = None
):

    documents = dense_retrieve(
    question,
    top_k=top_k,
    source_types=source_types
)

    if not documents:
        return {
            "answer": "Insufficient information.",
            "citations": [],
            "retrieved_chunks": [],
            "abstained": True
        }

    context_parts = []

    for doc in documents:

        metadata = doc.metadata

        context_parts.append(
            f"""
Document ID: {metadata.get('document_id')}
Source Type: {metadata.get('source_type')}
Page: {metadata.get('page_label', metadata.get('page', 'N/A'))}
Chunk ID: {metadata.get('chunk_id')}

Content:
{doc.page_content}
"""
        )

    context = "\n\n".join(context_parts)

    prompt = f"""
You are KnowledgeHub, a motor insurance knowledge assistant.

Answer the question using ONLY the supplied context.

Rules:
1. Do not invent facts.
2. Cite document IDs and page numbers.
3. Distinguish policy documents, SOPs and historical claims.
4. Historical claims are examples, not policy rules.
5. If evidence is insufficient, say exactly:
   "Insufficient information."
6. Do not infer individual claim facts from general documents.
7. Cite only sources that support your answer.
8. Use citations in the format [DOCUMENT_ID, page N].

Context:
{context}

Question:
{question}
"""

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite"
    )

    response = llm.invoke(prompt)

    # Convert Gemini response into plain text
    if isinstance(response.content, str):
        answer = response.content

    elif isinstance(response.content, list):
        answer = "\n".join(
            block.get("text", "")
            for block in response.content
            if isinstance(block, dict)
            and block.get("type") == "text"
        )

    else:
        answer = str(response.content)

    answer = answer.strip()

    # Determine whether Gemini abstained
    abstained = (
        not answer
        or "insufficient information" in answer.lower()
    )

    if abstained:
        answer = "Insufficient information."
        citations = []

    else:
        # Extract citations actually used in the answer
        cited_ids = re.findall(
            r"\b(?:POL|SOP|HIST)-\d{3}\b",
            answer
        )

        retrieved_ids = {
            doc.metadata.get("document_id")
            for doc in documents
        }

        citations = validate_citations(
    answer,
    documents
)

    return {
        "answer": answer,
        "citations": citations,
        "retrieved_chunks": [
            {
                "chunk_id": doc.metadata.get("chunk_id"),
                "document_id": doc.metadata.get("document_id"),
                "source_type": doc.metadata.get("source_type"),
                "page": doc.metadata.get("page"),
                "text": doc.page_content
            }
            for doc in documents
        ],
        "abstained": abstained
    }