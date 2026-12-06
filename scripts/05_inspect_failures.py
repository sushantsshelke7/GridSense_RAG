import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.retrieval.dense import DenseIndex, load_chunks
from app.retrieval.sparse import BM25Index
from app.retrieval.hybrid import HybridRetriever

chunks = load_chunks("data/chunks.jsonl")
by_id = {c["chunk_id"]: c for c in chunks}
hybrid = HybridRetriever(DenseIndex(chunks), BM25Index(chunks))
questions = json.loads(Path("data/eval/retrieval_questions.json").read_text(encoding="utf-8"))

for item in questions:
    results = hybrid.search(item["question"], k=3)
    if results[0][0]["chunk_id"] in item["gold"]:
        continue
    print("=" * 80)
    print("Q:", item["question"])
    print("GOLD:")
    for g in item["gold"]:
        print(f"   {g}: {by_id[g]['text']}")
    print("HYBRID TOP 3:")
    for c, s in results:
        mark = "*" if c["chunk_id"] in item["gold"] else " "
        print(f" {mark} {c['chunk_id']}: {c['text']}")