import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.generation.llm import make_llm
from app.retrieval.pipeline import KnowledgeRetriever
from app.retrieval.rewrite import make_rewriter

q = ("If we are planning to cut power for maintenance, how much advance warning "
     "should ordinary households and hospitals receive?")
gold = {"SOP-06-v1.0-2.1", "SOP-06-v1.0-2.2"}
r = KnowledgeRetriever(rewriter=make_rewriter(make_llm())).retrieve(q, k=10)
print("rewritten:", r.rewritten)
for n, (c, s) in enumerate(r.hits, 1):
    mark = "*" if c["chunk_id"] in gold else " "
    print(f"{mark}[{n:>2}] {s:6.2f} {c['chunk_id']}: {c['text'][:80]}")