import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()
key = os.environ["LLM_API_KEY"]
headers = {"Authorization": f"Bearer {key}"}

r = requests.get("https://api.groq.com/openai/v1/models", headers=headers, timeout=30)
print("models endpoint:", r.status_code)
if r.ok:
    ids = sorted(m["id"] for m in r.json()["data"])
    print("Models your key can use:")
    for i in ids:
        print("  ", i)

model = os.getenv("LLM_MODEL") or "llama-3.3-70b-versatile"
print(f"\nTiming 3 calls to {model}:")
for n in range(3):
    start = time.time()
    r = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers=headers, timeout=60,
        json={"model": model, "messages": [{"role": "user", "content": "Reply with one word: hello"}]},
    )
    took = time.time() - start
    if r.ok:
        print(f"  #{n + 1}: {took:4.1f}s -> {r.json()['choices'][0]['message']['content'].strip()[:30]!r}")
    else:
        print(f"  #{n + 1}: {took:4.1f}s FAIL {r.status_code}: {r.text[:200]}")