import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.generation.answer import answer_question
from app.generation.llm import FakeLLM
from app.retrieval.pipeline import KnowledgeRetriever

retriever, llm = KnowledgeRetriever(), FakeLLM()
answerable = [i["question"] for i in json.loads(Path("data/eval/retrieval_questions.json").read_text(encoding="utf-8"))]
unanswerable = json.loads(Path("data/eval/unanswerable_questions.json").read_text(encoding="utf-8"))

ans_results = [answer_question(retriever, llm, q) for q in answerable]
una_results = [answer_question(retriever, llm, q) for q in unanswerable]

wrongly_refused = [a for a in ans_results if a.refused]
wrongly_answered = [a for a in una_results if not a.refused]

print(f"Answerable:   {len(ans_results) - len(wrongly_refused)}/{len(ans_results)} answered, {len(wrongly_refused)} refused")
print(f"Unanswerable: {len(una_results) - len(wrongly_answered)}/{len(una_results)} refused, {len(wrongly_answered)} wrongly answered")
correct = (len(ans_results) - len(wrongly_refused)) + (len(una_results) - len(wrongly_answered))
print(f"Behaviour accuracy (answer vs refuse as expected): {correct}/{len(ans_results) + len(una_results)}")

print("\nAnswerable questions that were refused:")
for a in wrongly_refused:
    print(f"  zone={a.zone:<6} score={a.top_score:6.2f}  {a.question}")

a = answer_question(retriever, llm, "How many complaints within 20 minutes make a probable feeder outage?")
print("\nExample answer object:")
print(" ", a.answer)
print("  citations:", [(c["doc_id"], c["clause"], c["page"]) for c in a.citations])