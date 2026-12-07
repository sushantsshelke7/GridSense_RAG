import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.generation.answer import answer_question
from app.generation.llm import make_llm
from app.retrieval.pipeline import KnowledgeRetriever

llm = make_llm()
print("llm:", type(llm).__name__, getattr(llm, "model", ""))

start = time.time()
print("plain call:", llm.complete("Reply with one word.", "Say hello."))
print(f"  took {time.time() - start:.1f}s")

retriever = KnowledgeRetriever()
for q in [
    "How long do we have to restore power in a village?",
    "What should I do if a wire is lying on the road?",
    "What is the penalty for meter tampering?",
]:
    start = time.time()
    a = answer_question(retriever, llm, q)
    print("\nQ:", q)
    print(f"  zone={a.zone} refused={a.refused} notes={a.notes}  ({time.time() - start:.1f}s)")
    print("  answer:", a.answer)
    print("  citations:", [(c["doc_id"], c["version"], c["clause"]) for c in a.citations])