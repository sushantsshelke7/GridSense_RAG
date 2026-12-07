import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.generation.answer import answer_question
from app.generation.judge import make_judge
from app.generation.llm import make_llm
from app.retrieval.pipeline import KnowledgeRetriever

# No thresholds are changed here. This is a single, final run.
llm = make_llm()
judge = make_judge(llm)
retriever = KnowledgeRetriever()
print("llm:", type(llm).__name__, getattr(llm, "model", ""))

data = json.loads(Path("data/eval/heldout_questions.json").read_text(encoding="utf-8"))

rows, start = [], time.time()
for item in data["answerable"]:
    a = answer_question(retriever, llm, item["question"], judge=judge)
    cited = {c["chunk_id"] for c in a.citations}
    gold = set(item["gold"])
    rows.append({"kind": "answerable", "question": item["question"], "zone": a.zone,
                 "top_score": round(a.top_score, 2), "refused": a.refused, "notes": a.notes,
                 "answer": a.answer, "gold": item["gold"],
                 "cited": sorted(cited), "cites_gold": bool(cited & gold),
                 "cites_all_gold": gold <= cited})
for q in data["unanswerable"]:
    a = answer_question(retriever, llm, q, judge=judge)
    rows.append({"kind": "unanswerable", "question": q, "zone": a.zone,
                 "top_score": round(a.top_score, 2), "refused": a.refused,
                 "notes": a.notes, "answer": a.answer})

ans = [r for r in rows if r["kind"] == "answerable"]
una = [r for r in rows if r["kind"] == "unanswerable"]
answered = [r for r in ans if not r["refused"]]
wrongly_answered = [r for r in una if not r["refused"]]
correct = len(answered) + (len(una) - len(wrongly_answered))

print(f"\nAnswerable:   {len(answered)}/{len(ans)} answered")
print(f"  cite at least one gold chunk: {sum(r['cites_gold'] for r in answered)}/{len(answered)}")
print(f"  cite ALL gold chunks:         {sum(r['cites_all_gold'] for r in answered)}/{len(answered)}")
print(f"Unanswerable: {len(una) - len(wrongly_answered)}/{len(una)} refused")
print(f"Behaviour accuracy: {correct}/{len(rows)} = {correct / len(rows):.3f}  ({time.time() - start:.0f}s)")

print("\nPER QUESTION")
for r in rows:
    tag = "ANS " if r["kind"] == "answerable" else "UNAN"
    out = "refused" if r["refused"] else "answered"
    print(f"[{tag}] zone={r['zone']:<6} score={r['top_score']:>6}  {out:<8} {r['question'][:70]}")
    if r["kind"] == "answerable" and not r["refused"] and not r["cites_all_gold"]:
        print(f"        gold={r['gold']} cited={r['cited']}")

print("\nWRONGLY REFUSED (answerable):")
for r in ans:
    if r["refused"]:
        print(f"  {r['notes']}  {r['question']}")
print("\nWRONGLY ANSWERED (unanswerable, the dangerous kind):")
for r in wrongly_answered:
    print(f"  {r['question']}\n    -> {r['answer']}")

Path("data/eval/heldout_run.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
print("\nSaved data/eval/heldout_run.json")