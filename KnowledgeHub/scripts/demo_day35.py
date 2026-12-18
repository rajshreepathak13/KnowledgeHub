from pprint import pprint

from knowledgehub.agents.gemini_tool_adapter import (
    run_claims_assistant
)


questions = [
    (
        "Review claim CLM-1004. What is its current status "
        "and does the policy appear to cover the reported "
        "front-bumper damage on the incident date?"
    ),
    (
        "For CLM-1004, also provide an indicative "
        "repair estimate."
    ),
    (
        "Review claim CLM-9999."
    ),
    (
        "Review claim CLM-1004. Retrieve its details, assess policy coverage on the incident date, and calculate an indicative repair estimate. Clearly label the assessment as preliminary."
    )
]


for index, question in enumerate(questions, start=1):

    print(f"\n{'=' * 60}")
    print(f"DEMO {index}")
    print(f"QUESTION: {question}")

    try:
        result = run_claims_assistant(question)

        print("\nANSWER:")
        print(result["answer"])

        print("\nTOOLS CALLED:")

        for call in result["tool_calls"]:
            print(
                call["tool_name"],
                "->",
                call["result"].get("status")
            )

        print("\nCOMPLETED:", result["completed"])

    except Exception as exc:
        print("ERROR:", type(exc).__name__, str(exc))