import json
from pathlib import Path

data = json.loads(Path("data/eval/heldout_questions.json").read_text(encoding="utf-8"))
ids = {json.loads(l)["chunk_id"] for l in
       Path("data/chunks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}

print("answerable:", len(data["answerable"]), " unanswerable:", len(data["unanswerable"]))
for item in data["answerable"]:
    bad = [g for g in item["gold"] if g not in ids]
    print("  BAD ID" if bad else "  ok    ", item["gold"], item["question"])