import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.retrieval.dense import DenseIndex, load_chunks
from app.retrieval.sparse import BM25Index
from app.retrieval.hybrid import HybridRetriever
from app.retrieval.rerank import Reranker

chunks = load_chunks("data/chunks.jsonl")
hybrid = HybridRetriever(DenseIndex(chunks), BM25Index(chunks))
reranker = Reranker()

questions = json.loads(Path("data/eval/retrieval_questions.json").read_text(encoding="utf-8"))
unanswerable = json.loads(Path("data/eval/unanswerable_questions.json").read_text(encoding="utf-8"))

POOL = 20   # how many hybrid results the reranker gets to see

def hybrid_only(q):
    return hybrid.search(q, k=POOL)

def hybrid_rerank(q):
    return reranker.rerank(q, hybrid.search(q, k=POOL), top_k=POOL)

print(f"{'method':<16} {'Hit@1':>6} {'Hit@3':>6} {'MRR':>6}")
for name, fn in {"hybrid": hybrid_only, "hybrid+rerank": hybrid_rerank}.items():
    h1 = h3 = 0
    rr = 0.0
    for item in questions:
        ids = [c["chunk_id"] for c, _ in fn(item["question"])]
        rank = next((i for i, cid in enumerate(ids, 1) if cid in item["gold"]), None)
        if rank != 1:
            print(f"  [{name}] rank={rank}: {item['question']}")
        if rank:
            rr += 1 / rank
            h1 += rank <= 1
            h3 += rank <= 3
    n = len(questions)
    print(f"{name:<16} {h1/n:>6.2f} {h3/n:>6.2f} {rr/n:>6.2f}\n")

# Do reranker scores separate answerable from unanswerable questions?
def top_score(q):
    return hybrid_rerank(q)[0][1]

ans = sorted(top_score(i["question"]) for i in questions)
una = sorted(top_score(q) for q in unanswerable)

print("Top-1 reranker score")
print("  answerable   : min %.2f  median %.2f  max %.2f" % (ans[0], ans[len(ans)//2], ans[-1]))
print("  unanswerable : min %.2f  median %.2f  max %.2f" % (una[0], una[len(una)//2], una[-1]))
print("\nUnanswerable questions, highest first:")
for q in sorted(unanswerable, key=top_score, reverse=True):
    print(f"  {top_score(q):6.2f}  {q}")
print("\nLowest-scoring answerable questions:")
for i in sorted(questions, key=lambda i: top_score(i["question"]))[:5]:
    print(f"  {top_score(i['question']):6.2f}  {i['question']}")