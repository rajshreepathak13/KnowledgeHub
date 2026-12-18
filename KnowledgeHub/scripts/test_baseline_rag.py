from pprint import pprint

from knowledgehub.rag.baseline_rag import answer_question


question = (
    "Does third-party-only insurance cover "
    "damage to the policyholder's own vehicle?"
)

result = answer_question(question)

pprint(result)