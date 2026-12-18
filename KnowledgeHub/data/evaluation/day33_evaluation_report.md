KnowledgeHub Day 33 Evaluation Report
Objective
Evaluate grounded retrieval and question answering for the Northstar Assurance Motor Claims Assistant.

Dataset
Total golden questions: 20

Policy questions: 8
SOP questions: 6
Historical claim questions: 4
Unanswerable questions: 2
Retrieval Evaluation
Method	Recall@5	MRR@5
Dense	1.0000	1.0000
BM25	0.9722	0.8704
Hybrid RRF	1.0000	0.9722
Observations
Dense retrieval achieved the highest MRR@5 on the current golden dataset.

Hybrid RRF achieved the same Recall@5 as dense retrieval but a slightly lower MRR@5.

BM25 performed below the other two methods.

Answer Evaluation
Citation validity: Pending confirmation

Fact coverage proxy: Pending confirmation

Abstention accuracy: Pending confirmation

API
Endpoint: POST /knowledge/query

Implemented using FastAPI.

Known Limitations
Cross-encoder reranking remains pending.
Original date metadata requirements were temporarily relaxed.
Citation validation currently checks document IDs, not complete passage-level support.
Faithfulness requires additional evidence-based evaluation.
Conclusion
Dense retrieval, BM25, hybrid RRF, grounded Gemini answer generation, and the FastAPI endpoint have been implemented.

Final acceptance remains pending for the outstanding requirements.