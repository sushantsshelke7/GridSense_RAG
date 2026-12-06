import json
import sys
from collections import Counter
from pathlib import Path

# Lets this script import the `app` package. We'll replace this with
# a proper pyproject.toml when we build the FastAPI service.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ingestion.parse import parse_all

DOCS = Path("data/documents")
OUT = Path("data/chunks.jsonl")

chunks = parse_all(DOCS)

ids = [c["chunk_id"] for c in chunks]
assert len(ids) == len(set(ids)), "duplicate chunk_id found"

OUT.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in chunks), encoding="utf-8")

print(f"{len(chunks)} chunks written to {OUT}\n")
counts = Counter((c["doc_id"], c["version"], c["status"]) for c in chunks)
for (doc, ver, status), n in sorted(counts.items()):
    print(f"{doc:<9} v{ver:<4} {status:<11} {n} chunks")

def show(chunk_id):
    c = next(c for c in chunks if c["chunk_id"] == chunk_id)
    print(f"\n--- {chunk_id} (page {c['page']}, {c['status']}) ---")
    print("TEXT:      ", c["text"])
    print("EMBED_TEXT:", c["embed_text"].replace("\n", " || "))

show("GUIDE-01-v1.0-3.T1")      # a table row
show("SOP-02-v2.0-5.2")         # a clause that needs its section for context
show("SOP-02-v1.0-4.1")         # the superseded one
show("SOP-01-v1.0-1.1")         # a wrapped (two-line) clause