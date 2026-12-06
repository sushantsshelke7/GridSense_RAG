import pymupdf
from pathlib import Path

DOCS = Path("data/documents")
OUT = Path("scripts/pdf_dump.txt")

lines = []
for path in sorted(DOCS.glob("*.pdf")):
    doc = pymupdf.open(path)
    lines.append("=" * 70)
    lines.append(f"{path.name} | pages: {len(doc)}")
    for page in doc:
        lines.append(f"--- page {page.number + 1} ---")
        lines.append(page.get_text())

OUT.write_text("\n".join(lines), encoding="utf-8")
print(f"Read {len(list(DOCS.glob('*.pdf')))} PDFs -> {OUT}")