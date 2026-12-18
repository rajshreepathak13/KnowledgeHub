def recall_at_k(retrieved_ids, expected_ids, k=5):
    if not expected_ids:
        return None

    retrieved = set(retrieved_ids[:k])
    expected = set(expected_ids)

    return len(retrieved & expected) / len(expected)


def reciprocal_rank(retrieved_ids, expected_ids):
    if not expected_ids:
        return None

    for rank, doc_id in enumerate(retrieved_ids, start=1):
        if doc_id in expected_ids:
            return 1 / rank

    return 0.0