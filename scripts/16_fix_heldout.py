import json
from pathlib import Path

path = Path("data/eval/heldout_questions.json")
data = json.loads(path.read_text(encoding="utf-8"))

data["unanswerable"] = [
    "How long does each residential area stay switched off during a load-shedding rotation?",
    "What type of oil should be used to top up a transformer with a low oil level?",
    "What happens to the customer's connection if tampering is confirmed at the re-inspection after 30 days?",
    "What phone number should the control room call to report a fire or electrical accident to the fire department?",
    "How many people must be present in a line patrol team before they can be sent out?",
    "If a customer receives an incorrect electricity bill, what is the maximum compensation they can claim for the delay in resolving their complaint?",
]

path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
print("answerable:", len(data["answerable"]), " unanswerable:", len(data["unanswerable"]))
for q in data["unanswerable"]:
    print("-", q)