import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.generation.judge import JUDGE_SYSTEM
from app.generation.llm import make_llm
from app.generation.prompt import build_user_prompt
from app.retrieval.pipeline import KnowledgeRetriever

rows = json.loads(Path("data/eval/heldout_run.json").read_text(encoding="utf-8"))
llm, retriever = make_llm(), KnowledgeRetriever()

print("WHY THE UNANSWERABLE QUESTIONS WERE REFUSED")
for r in rows:
    if r["kind"] == "unanswerable":
        print(f"  zone={r['zone']:<6} notes={r['notes']}  {r['question'][:60]}")

print("\nWRONGLY REFUSED QUESTIONS")
for r in rows:
    if r["kind"] == "answerable" and r["refused"]:
        res = retriever.retrieve(r["question"])
        print("=" * 80)
        print("Q:", r["question"])
        print("GOLD:", r["gold"])
        for c, s in res.hits:
            print(f"  {s:6.2f} {c['chunk_id']}: {c['text'][:90]}")
        try:
            verdict = llm.complete(JUDGE_SYSTEM, build_user_prompt(r["question"], res.hits))
        except Exception as e:
            verdict = f"ERROR: {e}"
        print("JUDGE SAID:", repr(verdict))