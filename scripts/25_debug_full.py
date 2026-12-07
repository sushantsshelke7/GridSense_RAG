import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.generation.llm import make_llm
from app.generation.prompt import SYSTEM_PROMPT, build_user_prompt
from app.retrieval.pipeline import KnowledgeRetriever
from app.retrieval.rewrite import make_rewriter

q = sys.argv[1]
llm = make_llm()
r = KnowledgeRetriever(rewriter=make_rewriter(llm)).retrieve(q, k=5)
print("zone:", r.zone, " score:", round(r.top_score, 2), " rewritten:", r.rewritten)
for n, (c, s) in enumerate(r.hits, 1):
    print(f"[{n}] {s:6.2f} {c['chunk_id']}: {c['text'][:90]}")
print("\nRAW MODEL OUTPUT:", repr(llm.complete(SYSTEM_PROMPT, build_user_prompt(q, r.hits))))