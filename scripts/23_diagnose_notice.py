import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.generation.llm import make_llm
from app.retrieval.pipeline import KnowledgeRetriever
from app.retrieval.rewrite import make_rewriter

q = ("If we are planning to cut power for maintenance, how much advance warning "
     "should ordinary households and hospitals receive?")
r = KnowledgeRetriever(rewriter=make_rewriter(make_llm())).retrieve(q, k=3)
print("rewritten:", r.rewritten)
for n, (c, s) in enumerate(r.hits, 1):
    print(f"[{n}] {s:6.2f} {c['chunk_id']}: {c['text'][:90]}")