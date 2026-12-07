import json
from pathlib import Path

p = Path("data/eval/heldout3_questions.json")
d = json.loads(p.read_text(encoding="utf-8"))

for item in d["answerable"]:
    if item["gold"] == ["STD-01-v1.0-4.1"]:
        item["gold"] = ["STD-01-v1.0-4.1", "SOP-06-v1.0-2.1"]

d["unanswerable"] = [
    "How long must a hazard report stay open before a human supervisor is allowed to close it?"
    if "police" in q else q
    for q in d["unanswerable"]
]

p.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
print(len(d["answerable"]), "answerable,", len(d["unanswerable"]), "unanswerable")