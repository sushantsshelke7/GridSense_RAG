import json
import sys
from pathlib import Path

name = sys.argv[1] if len(sys.argv) > 1 else "heldout_questions.json"
data = json.loads(Path("data/eval", name).read_text(encoding="utf-8"))
ids = {json.loads(l)["chunk_id"] for l in
       Path("data/chunks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}

print("answerable:", len(data["answerable"]), " unanswerable:", len(data["unanswerable"]))
for item in data["answerable"]:
    bad = [g for g in item["gold"] if g not in ids]
    print("  BAD ID" if bad else "  ok    ", item["gold"], item["question"][:80])
for q in data["unanswerable"]:
    print("  UNAN  ", q)