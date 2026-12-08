import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.generation.answer import answer_question
from app.generation.faithfulness import make_checker
from app.generation.judge import make_judge
from app.generation.llm import CachedLLM, FakeLLM, make_llm
from app.retrieval.pipeline import KnowledgeRetriever
from app.retrieval.rewrite import make_rewriter


class Strict:
    """Counts LLM errors so an infrastructure failure can never look like a system refusal."""

    def __init__(self, inner):
        self.inner, self.errors = inner, 0

    def complete(self, system, user):
        try:
            return self.inner.complete(system, user)
        except Exception:
            self.errors += 1
            raise

    def __getattr__(self, name):
        return getattr(self.inner, name)


# No thresholds or prompts are changed inside this script.
base_llm = make_llm()
if isinstance(base_llm, FakeLLM):
    print("INVALID RUN: LLM_API_KEY is not set (FakeLLM active). Set a real API key in .env.", file=sys.stderr)
    sys.exit(1)

llm = Strict(CachedLLM(base_llm))
judge = make_judge(llm)
checker = make_checker(llm)
retriever = KnowledgeRetriever(rewriter=make_rewriter(llm))
print("llm:", type(base_llm).__name__, getattr(llm, "model", ""))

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
    SETS["held-out 3 (seen)"] = (h3["answerable"], h3["unanswerable"])
if (E / "train_extra_questions.json").exists():
    te = load("train_extra_questions.json")
    SETS["train_extra (tuning)"] = (te["answerable"], te["unanswerable"])
if (E / "heldout4_questions.json").exists():
    h4 = load("heldout4_questions.json")
    SETS["held-out 4 (CLEAN)"] = (h4["answerable"], h4["unanswerable"])

only = os.getenv("ONLY")
if only:
    SETS = {k: v for k, v in SETS.items() if only in k}
print("sets:", list(SETS))

rows, start = [], time.time()
for sname, (ans, una) in SETS.items():
    for item in ans:
        gold = set(item["gold"])
        r5 = retriever.retrieve(item["question"], k=5)
        ids5 = [c["chunk_id"] for c, _ in r5.hits]
        rank3 = next((i for i, cid in enumerate(ids5[:3], 1) if cid in gold), None)
        rank5 = next((i for i, cid in enumerate(ids5, 1) if cid in gold), None)
        a = answer_question(retriever, llm, item["question"], judge=judge, checker=checker)
        cited = {c["chunk_id"] for c in a.citations}
        rows.append({
            "set": sname, "kind": "ans", "question": item["question"], "zone": a.zone,
            "score": round(a.top_score, 2), "refused": a.refused, "notes": a.notes,
            "answer": a.answer, "gold": item["gold"], "rank": rank3, "rank5": rank5,
            "cites_any": bool(cited & gold), "cites_all": gold <= cited,
        })
    for q in una:
        a = answer_question(retriever, llm, q, judge=judge, checker=checker)
        rows.append({
            "set": sname, "kind": "una", "question": q, "zone": a.zone,
            "score": round(a.top_score, 2), "refused": a.refused,
            "notes": a.notes, "answer": a.answer,
        })

if llm.errors:
    print(f"\nINVALID RUN: {llm.errors} LLM errors (quota or network). Not reporting. Rerun later; the cache resumes.")
    sys.exit(1)

print(f"\n{'set':<28} {'ans':>5} {'any':>5} {'all':>5} {'refus':>6} {'acc':>6} {'Hit@3':>6} {'Hit@5':>6} {'MRR@3':>6}")
for sname in SETS:
    A = [r for r in rows if r["set"] == sname and r["kind"] == "ans"]
    U = [r for r in rows if r["set"] == sname and r["kind"] == "una"]
    done = [r for r in A if not r["refused"]]
    ok_u = [r for r in U if r["refused"]]
    n = len(A) + len(U)
    acc = (len(done) + len(ok_u)) / n
    hit3 = sum(r["rank"] is not None for r in A) / len(A)
    hit5 = sum(r["rank5"] is not None for r in A) / len(A)
    mrr = sum(1 / r["rank"] for r in A if r["rank"]) / len(A)
    print(f"{sname:<28} {len(done):>2}/{len(A):<2} {sum(r['cites_any'] for r in done):>2}/{len(done):<2}"
          f" {sum(r['cites_all'] for r in done):>2}/{len(done):<2} {len(ok_u):>3}/{len(U):<2}"
          f" {acc:>6.3f} {hit3:>6.2f} {hit5:>6.2f} {mrr:>6.2f}")

tot = len(rows)
good = sum((r["kind"] == "ans") != r["refused"] for r in rows)
print(f"\nALL {tot} questions: behaviour accuracy {good}/{tot} = {good / tot:.3f}  ({time.time() - start:.0f}s)")

print("\nFAILURES")
for r in rows:
    tag = r["set"][:11]
    if r["kind"] == "ans" and r["refused"]:
        if r["rank5"] is None:
            kind = "RETRIEVAL (gold not in top 5)"
        elif r["rank"] is None:
            kind = "GENERATION/JUDGE/CHECKER (gold at rank 4-5, not top 3)"
        else:
            kind = "GENERATION/JUDGE/CHECKER (gold in top 3)"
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

out_file = E / ("only_run.json" if only else "all_run.json")
out_file.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\nSaved {out_file}")
print(f"LLM calls: {llm.misses} new, {llm.hits} from cache")
