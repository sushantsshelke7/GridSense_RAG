import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.generation.answer import answer_question
from app.generation.faithfulness import make_checker
from app.generation.judge import make_judge
from app.generation.llm import CachedLLM, make_llm
from app.retrieval.pipeline import KnowledgeRetriever
from app.retrieval.rewrite import make_rewriter

# No thresholds or prompts are changed inside this script.
llm = CachedLLM(make_llm())
judge = make_judge(llm)
checker = make_checker(llm)
retriever = KnowledgeRetriever(rewriter=make_rewriter(llm))
print("llm:", type(llm).__name__, getattr(llm, "model", ""))

E = Path("data/eval")
load = lambda n: json.loads((E / n).read_text(encoding="utf-8"))
h1, h2 = load("heldout_questions.json"), load("heldout2_questions.json")
SETS = {
    "dev (tuned on, optimistic)": (load("retrieval_questions.json"), load("unanswerable_questions.json")),
    "held-out 1 (seen)": (h1["answerable"], h1["unanswerable"]),
    "held-out 2 (seen)": (h2["answerable"], h2["unanswerable"]),
}
if (E / "heldout3_questions.json").exists():
    h3 = load("heldout3_questions.json")
    SETS["held-out 3 (CLEAN)"] = (h3["answerable"], h3["unanswerable"])

rows, start = [], time.time()
for sname, (ans, una) in SETS.items():
    for item in ans:
        gold = set(item["gold"])
        r = retriever.retrieve(item["question"], k=3)          # retrieval metrics use top 3
        ids = [c["chunk_id"] for c, _ in r.hits]
        rank = next((i for i, cid in enumerate(ids, 1) if cid in gold), None)
        a = answer_question(retriever, llm, item["question"], judge=judge, checker=checker)
        cited = {c["chunk_id"] for c in a.citations}
        rows.append({"set": sname, "kind": "ans", "question": item["question"], "zone": a.zone,
                     "score": round(a.top_score, 2), "refused": a.refused, "notes": a.notes,
                     "answer": a.answer, "gold": item["gold"], "rank": rank,
                     "cites_any": bool(cited & gold), "cites_all": gold <= cited})
    for q in una:
        a = answer_question(retriever, llm, q, judge=judge, checker=checker)
        rows.append({"set": sname, "kind": "una", "question": q, "zone": a.zone,
                     "score": round(a.top_score, 2), "refused": a.refused,
                     "notes": a.notes, "answer": a.answer})

print(f"\n{'set':<28} {'ans':>5} {'any':>5} {'all':>5} {'refus':>6} {'acc':>6} {'Hit@3':>6} {'MRR':>5}")
for sname in SETS:
    A = [r for r in rows if r["set"] == sname and r["kind"] == "ans"]
    U = [r for r in rows if r["set"] == sname and r["kind"] == "una"]
    done = [r for r in A if not r["refused"]]
    ok_u = [r for r in U if r["refused"]]
    n = len(A) + len(U)
    acc = (len(done) + len(ok_u)) / n
    hit3 = sum(r["rank"] is not None for r in A) / len(A)
    mrr = sum(1 / r["rank"] for r in A if r["rank"]) / len(A)
    print(f"{sname:<28} {len(done):>2}/{len(A):<2} {sum(r['cites_any'] for r in done):>2}/{len(done):<2}"
          f" {sum(r['cites_all'] for r in done):>2}/{len(done):<2} {len(ok_u):>3}/{len(U):<2} {acc:>6.3f} {hit3:>6.2f} {mrr:>5.2f}")

tot = len(rows)
good = sum((r["kind"] == "ans") != r["refused"] for r in rows)
print(f"\nALL {tot} questions: behaviour accuracy {good}/{tot} = {good / tot:.3f}  ({time.time() - start:.0f}s)")

print("\nFAILURES")
for r in rows:
    tag = r["set"][:11]
    if r["kind"] == "ans" and r["refused"]:
        kind = "RETRIEVAL (gold not in top 3)" if r["rank"] is None else "JUDGE/CHECKER/GENERATION (gold was retrieved)"
        print(f"  [{tag}] wrongly refused, {kind}, zone={r['zone']} score={r['score']}\n     {r['question']}\n     notes={r['notes']}")
    if r["kind"] == "una" and not r["refused"]:
        print(f"  [{tag}] WRONGLY ANSWERED (dangerous)\n     {r['question']}\n     -> {r['answer']}")
    if r["kind"] == "ans" and not r["refused"] and not r["cites_any"]:
        print(f"  [{tag}] answered but cited NO gold chunk\n     {r['question']}\n     -> {r['answer']}")

n_checker = sum(1 for r in rows if any("not supported by its citations" in x for x in r["notes"]))
print(f"\nRefusals caused by the faithfulness check: {n_checker}")
for r in rows:
    if any("not supported by its citations" in x for x in r["notes"]):
        print(f"  [{r['kind']}] {r['question'][:90]}\n     {r['notes']}")

Path("data/eval/all_run.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
print("\nSaved data/eval/all_run.json")

print(f"LLM calls: {llm.misses} new, {llm.hits} from cache")