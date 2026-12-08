"""Add or replace a document in the live index. Idempotent by (doc_id, version)."""
import hashlib
import json
import os
import threading
import uuid
from pathlib import Path

from app.ingestion.parse import parse_pdf

LOCK = threading.Lock()      # one ingestion at a time
MAX_BYTES = 5 * 1024 * 1024


class IngestError(Exception):
    """Bad upload. The message is safe to show to the client."""


def build_catalog(chunks: list[dict]) -> list[dict]:
    docs: dict = {}
    for c in chunks:
        d = docs.setdefault((c["doc_id"], c["version"]), {
            "doc_id": c["doc_id"], "title": c["doc_title"], "version": c["version"],
            "status": c["status"], "effective_date": c["effective_date"],
            "effective": c["effective_date"], "source_file": c["source_file"], "chunks": 0})
        d["chunks"] += 1
    return sorted(docs.values(), key=lambda d: (d["doc_id"], d["version"]))


def index_version(chunks_path: Path) -> str:
    return "chunks-" + hashlib.sha256(Path(chunks_path).read_bytes()).hexdigest()[:8]


def merge_chunks(existing: list[dict], new: list[dict]):
    """Returns (merged chunks, versions that were marked superseded).
    Same (doc_id, version) is replaced. A newer current version supersedes older current ones;
    an upload that is OLDER than the current version is stored as superseded."""
    doc_id, version = new[0]["doc_id"], new[0]["version"]
    kept = [dict(c) for c in existing if not (c["doc_id"] == doc_id and c["version"] == version)]
    new = [dict(c) for c in new]
    superseded: list[str] = []
    if new[0]["status"] == "current":
        current_same = [c for c in kept if c["doc_id"] == doc_id and c["status"] == "current"]
        if any(c["effective_date"] > new[0]["effective_date"] for c in current_same):
            for c in new:
                c["status"] = "superseded"
        else:
            for c in current_same:
                c["status"] = "superseded"
                c["status_raw"] = f"SUPERSEDED by version {version}"
                if c["version"] not in superseded:
                    superseded.append(c["version"])
    return kept + new, superseded


def write_chunks_atomic(path: Path, chunks: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path) + ".tmp")
    tmp.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in chunks), encoding="utf-8")
    os.replace(tmp, path)


def _writable_target_dir(docs_dir: Path, chunks_path: Path) -> Path:
    """Use docs_dir if writable; fall back to a writable uploads folder if docs_dir is mounted :ro."""
    override = os.getenv("KNOWLEDGE_UPLOAD_DIR")
    if override:
        p = Path(override)
        p.mkdir(parents=True, exist_ok=True)
        return p
    try:
        docs_dir.mkdir(parents=True, exist_ok=True)
        probe = docs_dir / f".probe-{uuid.uuid4().hex}"
        probe.write_bytes(b"")
        probe.unlink(missing_ok=True)
        return docs_dir
    except OSError:
        fallback = chunks_path.parent / "uploads"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def ingest_pdf(retriever, data: bytes, filename: str, docs_dir: Path, chunks_path: Path) -> dict:
    name = Path(filename or "").name            # strips any directory part (no path traversal)
    if not name.lower().endswith(".pdf"):
        raise IngestError("only .pdf files are accepted")
    if not data.startswith(b"%PDF"):
        raise IngestError("file is not a PDF")
    if len(data) > MAX_BYTES:
        raise IngestError("file is larger than 5 MB")

    target_dir = _writable_target_dir(docs_dir, chunks_path)
    tmp = target_dir / f".upload-{uuid.uuid4().hex}.pdf"
    tmp.write_bytes(data)
    try:
        try:
            new = parse_pdf(tmp)
        except ValueError as e:
            raise IngestError(f"document format not recognised: {e}")
        except Exception:
            raise IngestError("could not read the PDF")
        if not new:
            raise IngestError("no clauses found in the document")
        for c in new:
            c["source_file"] = name

        with LOCK:
            existing = list(retriever.chunks)
            doc_id, version = new[0]["doc_id"], new[0]["version"]
            replaced = any(c["doc_id"] == doc_id and c["version"] == version for c in existing)
            merged, superseded = merge_chunks(existing, new)
            hybrid = retriever.build_hybrid(merged)        # 1. build (live index untouched)
            write_chunks_atomic(chunks_path, merged)       # 2. persist
            os.replace(tmp, target_dir / name)             # 3. keep the source file
            retriever.chunks, retriever.hybrid = merged, hybrid   # 4. swap
        status = next(c["status"] for c in merged if c["doc_id"] == doc_id and c["version"] == version)
        return {"doc_id": doc_id, "version": version, "status": status, "chunks": len(new),
                "replaced": replaced, "superseded_versions": superseded}
    finally:
        tmp.unlink(missing_ok=True)