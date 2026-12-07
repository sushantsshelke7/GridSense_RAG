import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from app.generation.llm import make_llm
from app.retrieval.hybrid import rrf_fuse
from app.retrieval.pipeline import ANSWER_AT_OR_ABOVE, REFUSE_BELOW, KnowledgeRetriever
from app.retrieval.rewrite import make_rewriter

ret = KnowledgeRetriever()
rewrite = make_rewriter(make_llm())
cache = {}


def scored(q):
    """Return chunks with rerank scores under both modes (cached)."""
    if q in cache:
        return cache[q]
    shortlist = ret.hybrid.search(q, k=10)
    rw = rewrite(q)
    if rw != q:
        shortlist = rrf_fuse([shortlist, ret.hybrid.search(rw, k=10)], top_k=10)
    chunks = [c for c, _ in shortlist]
    s_orig = np.array(ret.reranker.model.predict([(q, c["embed_text"]) for c in chunks]))
    s_rw = np.array(ret.reranker.model.predict([(rw, c["embed_text"]) for c in chunks]))
    cache[q] = (chunks, s_orig, np.maximum(s_orig, s_rw))
    return cache[q]


def hits(q, mode):
    chunks, s_orig, s_max = scored(q)
    s = s_orig if mode == "orig" else s_max
    order = np.argsort(-s)[:3]
    return [(chunks[i]["chunk_id"], float(s[i])) for i in order]


def zone(top):
    return "answer" if top >= ANSWER_AT_OR_ABOVE else "refuse" if top < REFUSE_BELOW else "check"


qs = json.loads(Path("data/eval/retrieval_questions.json").read_text(encoding="utf-8"))
un = json.loads(Path("data/eval/unanswerable_questions.json").read_text(encoding="utf-8"))

print(f"{'mode':<6} {'Hit@1':>6} {'Hit@3':>6} {'MRR':>6}")
for mode in ("orig", "max"):
    h1 = h3 = 0
    rr = 0.0
    for item in qs:
        ids = [i for i, _ in hits(item["question"], mode)]
        rank = next((n for n, cid in enumerate(ids, 1) if cid in item["gold"]), None)
        if rank:
            rr += 1 / rank
            h1 += rank == 1
            h3 += rank <= 3
    n = len(qs)
    print(f"{mode:<6} {h1/n:>6.2f} {h3/n:>6.2f} {rr/n:>6.2f}")

print("\nZones")
for label, group in (("answerable", [i["question"] for i in qs]), ("unanswerable", un)):
    for mode in ("orig", "max"):
        z = {"answer": 0, "check": 0, "refuse": 0}
        for q in group:
            z[zone(hits(q, mode)[0][1])] += 1
        print(f"  {label:<13} {mode:<5} {z}")

print("\nUnanswerable top-1 under max mode (highest first):")
for q in sorted(un, key=lambda q: -hits(q, "max")[0][1]):
    print(f"  {hits(q, 'max')[0][1]:6.2f}  {q}")

q = "Who gets switched off last when demand is too high?"
chunks, s_orig, s_max = scored(q)
print("\nSwitched-off question, gold chunks:")
for i, c in enumerate(chunks):
    if c["chunk_id"] in ("SOP-05-v1.0-3.1", "SOP-05-v1.0-3.2"):
        print(f"  {c['chunk_id']}: in shortlist, orig={s_orig[i]:.2f}, max={s_max[i]:.2f}")