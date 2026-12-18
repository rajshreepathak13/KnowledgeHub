import re


def citation_validity(result):
    """
    Check whether cited document IDs occur
    in the retrieved context.
    """

    citations = result.get("citations", [])

    retrieved_ids = {
        chunk.get("document_id")
        for chunk in result.get("retrieved_chunks", [])
    }

    if not citations:
        return 1.0 if result.get("abstained") else 0.0

    valid = sum(
        citation in retrieved_ids
        for citation in citations
    )

    return valid / len(citations)


def faithfulness_score(result, key_facts):
    """
    Simple keyword-based faithfulness proxy.
    This is not a complete semantic faithfulness metric.
    """

    answer = result.get("answer", "").lower()

    if not key_facts:
        return None

    matched = 0

    for fact in key_facts:
        keywords = re.findall(
            r"\b\w+\b",
            fact.lower()
        )

        if keywords and all(
            word in answer
            for word in keywords
        ):
            matched += 1

    return matched / len(key_facts)


def abstention_accuracy(result, answerable):
    expected_abstention = not answerable

    return int(
        result.get("abstained") == expected_abstention
    )