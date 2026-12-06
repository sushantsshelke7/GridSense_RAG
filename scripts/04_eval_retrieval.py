import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.retrieval.dense import DenseIndex, load_chunks
from app.retrieval.sparse import BM25Index
from app.retrieval.hybrid import HybridRetriever

chunks = load_chunks("data/chunks.jsonl")
dense, sparse = DenseIndex(chunks), BM25Index(chunks)
hybrid = HybridRetriever(dense, sparse)

questions = json.loads(Path("data/eval/retrieval_questions.json").read_text(encoding="utf-8"))
unanswerable = json.loads(Path("data/eval/unanswerable_questions.json").read_text(encoding="utf-8"))

METHODS = {
    "dense":  lambda q: dense.search(q, k=10),
    "bm25":   lambda q: sparse.search(q, k=10),
    "hybrid": lambda q: hybrid.search(q, k=10),
}

print(f"{'method':<8} {'Hit@1':>6} {'Hit@3':>6} {'Hit@5':>6} {'MRR':>6}")
misses = {}
for name, fn in METHODS.items():
    hits = {1: 0, 3: 0, 5: 0}
    rr = 0.0
    misses[name] = []
    for item in questions:
        ids = [c["chunk_id"] for c, _ in fn(item["question"])]
        rank = next((i for i, cid in enumerate(ids, 1) if cid in item["gold"]), None)
        if rank != 1:
            print(f"  [{name}] rank={rank}: {item['question']}")
        if rank is None:
            misses[name].append((item["question"], ids[:3]))
            continue
        rr += 1 / rank
        for k in hits:
            hits[k] += rank <= k
    n = len(questions)
    print(f"{name:<8} {hits[1]/n:>6.2f} {hits[3]/n:>6.2f} {hits[5]/n:>6.2f} {rr/n:>6.2f}")

print("\nQuestions where the gold chunk was NOT in the top 10:")
for name, ms in misses.items():
    for q, top in ms:
        print(f"  [{name}] {q}\n           got: {top}")

print("\nTop-1 scores for ANSWERABLE questions (dense cosine / BM25):")
for item in questions:
    d = dense.search(item["question"], k=1)[0][1]
    s = sparse.search(item["question"], k=1)
    print(f"  {d:.3f} / {s[0][1] if s else 0:6.2f}  {item['question'][:60]}")

print("\nTop-1 scores for UNANSWERABLE questions:")
for q in unanswerable:
    d = dense.search(q, k=1)[0][1]
    s = sparse.search(q, k=1)
    print(f"  {d:.3f} / {s[0][1] if s else 0:6.2f}  {q}")