import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.generation.llm import make_llm
from app.generation.prompt import SYSTEM_PROMPT, build_user_prompt
from app.generation.verify import verify
from app.retrieval.pipeline import KnowledgeRetriever

q = sys.argv[1] if len(sys.argv) > 1 else "How long do we have to restore power in a village?"
r = KnowledgeRetriever().retrieve(q)
print("zone:", r.zone, " top_score:", round(r.top_score, 2))

user = build_user_prompt(q, r.hits)
print("\n--- PROMPT SENT TO THE MODEL ---")
print(user)

text = make_llm().complete(SYSTEM_PROMPT, user)
print("\n--- RAW MODEL OUTPUT (repr shows hidden characters) ---")
print(repr(text))
print("\nverify:", verify(text, len(r.hits)))