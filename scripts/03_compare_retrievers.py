import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.retrieval.dense import DenseIndex, load_chunks
from app.retrieval.sparse import BM25Index

chunks = load_chunks("data/chunks.jsonl")
dense = DenseIndex(chunks)
sparse = BM25Index(chunks)

QUERIES = [
    "How long do we have to restore power in a village?",      # paraphrase, no shared words
    "SOP-03 re-energisation",                                   # exact identifier
    "earthing resistance 5 ohms",                               # exact number
    "the house is empty and uses almost no electricity",        # meaning, not wording
    "can we turn the power back on after a fallen wire?",       # meaning + a safety rule
]

def show(title, results):
    print(f"  {title}")
    if not results:
        print("    (no results)")
    for chunk, score in results:
        print(f"    {score:6.3f}  {chunk['chunk_id']:<22} {chunk['text'][:70]}")

for q in QUERIES:
    print("\n" + "=" * 90)
    print("QUERY:", q)
    show("DENSE (cosine)", dense.search(q, k=3))
    show("BM25", sparse.search(q, k=3))