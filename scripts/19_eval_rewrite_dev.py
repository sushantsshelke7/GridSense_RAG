import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.generation.llm import make_llm
from app.retrieval.pipeline import KnowledgeRetriever
from app.retrieval.rewrite import make_rewriter

llm = make_llm()
plain = KnowledgeRetriever()
rewritten = KnowledgeRetriever(rewriter=make_rewriter(llm))
rewrite = make_rewriter(llm)

questions = json.loads(Path("data/eval/retrieval_questions.json").read_text(encoding="utf-8"))
unanswerable = json.loads(Path("data/eval/unanswerable_questions.json").read_text(encoding="utf-8"))


def rank_of(r, gold):
    ids = [c["chunk_id"] for c, _ in r.hits]
    return next((i for i, cid in enumerate(ids, 1) if cid in gold), None)


print(f"{'':<10} {'Hit@1':>6} {'Hit@3':>6} {'MRR':>6}")
for name, ret in (("plain", plain), ("rewrite", rewritten)):
    h1 = h3 = 0
    rr = 0.0
    for item in questions:
        rank = rank_of(ret.retrieve(item["question"], k=3), item["gold"])
        if rank:
            rr += 1 / rank
            h1 += rank == 1
            h3 += rank <= 3
    n = len(questions)
    print(f"{name:<10} {h1/n:>6.2f} {h3/n:>6.2f} {rr/n:>6.2f}")

print("\nZones (plain -> rewrite)")
for label, qs in (("answerable", [i["question"] for i in questions]), ("unanswerable", unanswerable)):
    for name, ret in (("plain", plain), ("rewrite", rewritten)):
        z = {"answer": 0, "check": 0, "refuse": 0}
        for q in qs:
            z[ret.retrieve(q).zone] += 1
        print(f"  {label:<13} {name:<8} {z}")

print("\nSample rewrites")
for q in ["Who gets switched off last when demand is too high?",
          "A customer says a live wire is down on the road. What do we tell them?",
          "During the yearly inspection, which parts need a heat-scanning device?"]:
    print(f"  {q}\n    -> {rewrite(q)}")