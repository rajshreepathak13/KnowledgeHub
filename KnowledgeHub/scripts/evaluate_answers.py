import json
from pathlib import Path
from statistics import mean

from knowledgehub.rag.baseline_rag import answer_question

from knowledgehub.evaluation.answer_metrics import (
    citation_validity,
    faithfulness_score,
    abstention_accuracy
)


def evaluate_answers():

    path = Path(
        "data/evaluation/golden_questions.json"
    )

    with open(path, encoding="utf-8") as file:
        questions = json.load(file)

    citation_scores = []
    faithfulness_scores = []
    abstention_scores = []

    for item in questions:

        print(f"\nEvaluating {item['id']}")

        result = answer_question(item["question"])

        citation = citation_validity(result)

        faithfulness = faithfulness_score(
            result,
            item["key_facts"]
        )

        abstention = abstention_accuracy(
            result,
            item["answerable"]
        )

        citation_scores.append(citation)

        if faithfulness is not None:
            faithfulness_scores.append(faithfulness)

        abstention_scores.append(abstention)

        print("Citation validity:", citation)
        print("Fact coverage proxy:", faithfulness)
        print("Abstention accuracy:", abstention)

    print("\nFINAL ANSWER EVALUATION")

    print(
        "Citation validity:",
        round(mean(citation_scores), 4)
    )

    print(
        "Fact coverage proxy:",
        round(mean(faithfulness_scores), 4)
    )

    print(
        "Abstention accuracy:",
        round(mean(abstention_scores), 4)
    )


if __name__ == "__main__":
    evaluate_answers()