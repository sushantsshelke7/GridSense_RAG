import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.generation.answer import answer_question
from app.generation.judge import make_judge
from app.generation.llm import make_llm
from app.retrieval.pipeline import KnowledgeRetriever

llm = make_llm()
judge = make_judge(llm)
retriever = KnowledgeRetriever()
print("llm:", type(llm).__name__, getattr(llm, "model", ""))

answerable = json.loads(Path("data/eval/retrieval_questions.json").read_text(encoding="utf-8"))
unanswerable = json.loads(Path("data/eval/unanswerable_questions.json").read_text(encoding="utf-8"))

rows, start = [], time.time()
for item in answerable:
    a = answer_question(retriever, llm, item["question"], judge=judge)
    cited = {c["chunk_id"] for c in a.citations}
    rows.append({"kind": "answerable", "question": item["question"], "zone": a.zone,
                 "refused": a.refused, "notes": a.notes, "answer": a.answer,
                 "cites_gold": bool(cited & set(item["gold"]))})
for q in unanswerable:
    a = answer_question(retriever, llm, q, judge=judge)
    rows.append({"kind": "unanswerable", "question": q, "zone": a.zone,
                 "refused": a.refused, "notes": a.notes, "answer": a.answer, "cites_gold": None})

ans = [r for r in rows if r["kind"] == "answerable"]
una = [r for r in rows if r["kind"] == "unanswerable"]
answered = [r for r in ans if not r["refused"]]
wrongly_refused = [r for r in ans if r["refused"]]
wrongly_answered = [r for r in una if not r["refused"]]
rescued = [r for r in answered if r["zone"] == "check"]

print(f"\nAnswerable:   {len(answered)}/{len(ans)} answered ({len(rescued)} rescued by the judge)")
print(f"  of those answered, cite a gold chunk: {sum(r['cites_gold'] for r in answered)}/{len(answered)}")
print(f"Unanswerable: {len(una) - len(wrongly_answered)}/{len(una)} refused")
correct = len(answered) + (len(una) - len(wrongly_answered))
print(f"Behaviour accuracy: {correct}/{len(rows)} = {correct / len(rows):.3f}   ({time.time() - start:.0f}s total)")

print("\nANSWERABLE but refused:")
for r in wrongly_refused:
    print(f"  zone={r['zone']:<6} {r['notes']}  {r['question']}")
print("\nUNANSWERABLE but answered (the dangerous kind):")
for r in wrongly_answered:
    print(f"  {r['question']}\n    -> {r['answer']}")
print("\nAnswered but did NOT cite a gold chunk:")
for r in answered:
    if not r["cites_gold"]:
        print(f"  {r['question']}\n    -> {r['answer']}")

Path("data/eval/last_run.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
print("\nSaved data/eval/last_run.json")