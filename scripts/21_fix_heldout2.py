import json
from pathlib import Path

path = Path("data/eval/heldout2_questions.json")
data = json.loads(path.read_text(encoding="utf-8"))
a, u = data["answerable"], data["unanswerable"]

a[0]["question"] = ("If there is an unexpected power cut in a city, what is the longest time "
                    "allowed to get the supply back according to the official standard?")
a[2] = {"question": "Two calls come in at once: a hospital with no supply and a wire down "
                    "on a road. Which one do we deal with first, and what comes after that?",
        "gold": ["SOP-01-v1.0-5.1"]}
a[6] = {"question": "A feeder restart attempt has failed. Who do we notify, and can we "
                    "try restarting again straight away?",
        "gold": ["SOP-02-v2.0-4.1", "SOP-02-v2.0-4.2"]}
a[7] = {"question": "On which days and at what hours is planned maintenance usually done, "
                    "and what do we do with a complaint that comes in during such a shutdown?",
        "gold": ["SOP-06-v1.0-1.1", "SOP-06-v1.0-3.2"]}
u[0] = "How many hours before an inspection visit must the customer be told about it?"

path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
print("answerable:", len(a), " unanswerable:", len(u))
