"""Parse the SOP / GUIDE / STD PDFs into clause-level chunks with metadata."""
import re
from pathlib import Path

import pymupdf

# --- Patterns -------------------------------------------------------------
HEADER_RE = re.compile(r"^GridSense Distribution Co\.\s*\|")
FOOTER_RES = [re.compile(r"^Fictional training document"), re.compile(r"^Page \d+$")]
META_RE = re.compile(
    r"^Document (?P<doc_id>[A-Z]+-\d+) \| Version (?P<version>[\d.]+) \| "
    r"Effective (?P<effective>\d{4}-\d{2}-\d{2}) \| Status: (?P<status>.+)$"
)
SECTION_RE = re.compile(r"^(?P<num>\d+)\. (?P<title>.+)$")      # "3. Re-energisation"
CLAUSE_RE = re.compile(r"^(?P<num>\d+\.\d+) (?P<text>.+)$")      # "3.1 If no hazard..."

DOC_TYPES = {"SOP": "procedure", "STD": "standard", "GUIDE": "guide"}


def clean_lines(page_text: str) -> list[str]:
    """Drop blank lines and the repeated header/footer lines."""
    out = []
    for raw in page_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if HEADER_RE.match(line) or any(r.match(line) for r in FOOTER_RES):
            continue
        out.append(line)
    return out


def parse_pdf(path: Path) -> list[dict]:
    # 1. Read all pages into (page_number, line) pairs so we can cite pages later.
    doc = pymupdf.open(path)
    lines = []
    for page in doc:
        for line in clean_lines(page.get_text()):
            lines.append((page.number + 1, line))
    doc.close()

    # 2. Find the metadata line; the line just before it is the document title.
    meta = title = body = None
    for i, (_, line) in enumerate(lines):
        m = META_RE.match(line)
        if m:
            meta = m.groupdict()
            title = lines[i - 1][1]
            body = lines[i + 1:]
            break
    if meta is None:
        raise ValueError(f"No metadata line found in {path.name}")

    status_raw = meta["status"]
    status = "superseded" if status_raw.upper().startswith("SUPERSEDED") else "current"

    # 3. Walk the body: sections, clauses, continuation lines, and the table.
    items = []
    section_num, section_title = "", ""
    current = None

    def close_current():
        nonlocal current
        if current:
            current["text"] = " ".join(current["text"].split())
            items.append(current)
            current = None

    i = 0
    while i < len(body):
        page, line = body[i]

        # Table: header cells "Defect / Indication / Action", then 3 cells per row.
        if line == "Defect" and [t for _, t in body[i + 1:i + 3]] == ["Indication", "Action"]:
            close_current()
            i += 3
            cells = []
            while i < len(body) and not SECTION_RE.match(body[i][1]):
                cells.append(body[i][1])
                i += 1
            if len(cells) % 3:
                raise ValueError(f"Table in {path.name}: {len(cells)} cells, not a multiple of 3")
            for n in range(0, len(cells), 3):
                defect, indication, action = cells[n:n + 3]
                items.append({
                    "clause_no": f"{section_num}.T{n // 3 + 1}",
                    "text": f"Defect: {defect}. Indication: {indication}. Action: {action}.",
                    "page": page,
                    "section_num": section_num,
                    "section_title": section_title,
                })
            continue

        if m := SECTION_RE.match(line):
            close_current()
            section_num, section_title = m["num"], m["title"]
        elif m := CLAUSE_RE.match(line):
            close_current()
            current = {"clause_no": m["num"], "text": m["text"], "page": page,
                       "section_num": section_num, "section_title": section_title}
        elif current:
            current["text"] += " " + line          # wrapped continuation line
        else:
            raise ValueError(f"Unexpected line in {path.name}: {line!r}")
        i += 1
    close_current()

    # 4. Build final chunks with metadata and the context-prefixed embed_text.
    prefix = meta["doc_id"].split("-")[0]
    chunks = []
    for it in items:
        context = (f"{meta['doc_id']} v{meta['version']} ({title}) | "
                   f"Section {it['section_num']}: {it['section_title']}")
        chunks.append({
            "chunk_id": f"{meta['doc_id']}-v{meta['version']}-{it['clause_no']}",
            "doc_id": meta["doc_id"],
            "doc_title": title,
            "doc_type": DOC_TYPES.get(prefix, "other"),
            "version": meta["version"],
            "status": status,
            "status_raw": status_raw,
            "effective_date": meta["effective"],
            "section": f"{it['section_num']}. {it['section_title']}",
            "clause": it["clause_no"],
            "page": it["page"],
            "source_file": path.name,
            "text": it["text"],
            "embed_text": f"{context}\n{it['clause_no']} {it['text']}",
        })
    return chunks


def parse_all(docs_dir: Path) -> list[dict]:
    chunks = []
    for path in sorted(docs_dir.glob("*.pdf")):
        chunks.extend(parse_pdf(path))
    return chunks