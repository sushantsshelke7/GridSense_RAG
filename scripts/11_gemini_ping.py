import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(
    api_key=os.environ["LLM_API_KEY"],
    http_options=types.HttpOptions(timeout=60_000),
)

for model in ["gemini-3.6-flash", "gemini-3.5-flash", "gemini-2.5-flash"]:
    start = time.time()
    try:
        r = client.models.generate_content(model=model, contents="Reply with one word: hello")
        print(f"{model:<20} OK   {time.time() - start:5.1f}s  -> {(r.text or '').strip()[:40]!r}")
    except Exception as e:
        print(f"{model:<20} FAIL {time.time() - start:5.1f}s  -> {type(e).__name__}: {str(e)[:120]}")