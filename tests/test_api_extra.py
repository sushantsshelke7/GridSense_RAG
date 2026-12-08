import os
import shutil

os.environ["LLM_API_KEY"] = ""                       # tests never call the real LLM
os.environ["JWT_SECRET"] = "test-secret-not-for-production-0123456789"

import jwt
import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def token(role: str) -> dict:
    t = jwt.encode({"sub": "tester", "role": role}, os.environ["JWT_SECRET"], algorithm="HS256")
    return {"Authorization": f"Bearer {t}"}


def make_pdf(doc_id="SOP-09", version="1.0", effective="2025-01-01", rule="Test rule one."):
    text = "\n".join([
        f"GridSense Distribution Co.  |  {doc_id}  Test Procedure  |  Version {version}",
        "Fictional training document. Not a real regulation or procedure.",
        "Page 1",
        "Test Procedure",
        f"Document {doc_id} | Version {version} | Effective {effective} | Status: Current",
        "1. Scope",
        f"1.1 {rule}",
    ])
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 72), text, fontsize=9)
    data = doc.tobytes()
    doc.close()
    return data


def upload(client, data, role="admin", name="sop09.pdf"):
    return client.post("/api/v1/documents", headers=token(role),
                       files={"file": (name, data, "application/pdf")})


def versions(client, doc_id):
    docs = client.get("/api/v1/documents", headers=token("engineer")).json()["items"]
    return {d["version"]: (d["status"], d["chunks"]) for d in docs if d["doc_id"] == doc_id}


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    kb = tmp_path_factory.mktemp("kb")
    shutil.copy("data/chunks.jsonl", kb / "chunks.jsonl")
    mp = pytest.MonkeyPatch()
    mp.setenv("KNOWLEDGE_CHUNKS_PATH", str(kb / "chunks.jsonl"))
    mp.setenv("KNOWLEDGE_DOCS_DIR", str(kb / "docs"))
    with TestClient(create_app()) as c:
        yield c
    mp.undo()


# ---- streaming ----
def test_stream_emits_stages_then_answer_then_done(client):
    r = client.get("/api/v1/ask/stream", headers=token("engineer"),
                   params={"question": "How early must load shedding be announced?"})
    assert r.status_code == 200
    assert "text/event-stream" in r.headers["content-type"]
    body = r.text
    assert "event: stage" in body and "event: answer" in body
    assert body.index("event: answer") < body.index("event: done")


def test_stream_requires_token(client):
    r = client.get("/api/v1/ask/stream", params={"question": "How early must load shedding be announced?"})
    assert r.status_code == 401


def test_stream_validates_input(client):
    r = client.get("/api/v1/ask/stream", headers=token("engineer"), params={"question": "hi"})
    assert r.status_code == 422


# ---- document ingestion ----
def test_upload_requires_admin_role(client):
    assert upload(client, make_pdf(), role="engineer").status_code == 403


def test_upload_new_document_is_listed(client):
    r = upload(client, make_pdf())
    assert r.status_code == 201
    assert r.json()["doc_id"] == "SOP-09" and r.json()["chunks"] == 1
    assert versions(client, "SOP-09") == {"1.0": ("current", 1)}


def test_reupload_is_idempotent(client):
    r = upload(client, make_pdf())
    assert r.status_code == 200 and r.json()["replaced"] is True
    assert versions(client, "SOP-09") == {"1.0": ("current", 1)}     # no duplicate chunks


def test_newer_version_supersedes_the_old_one(client):
    r = upload(client, make_pdf(version="2.0", effective="2026-01-01", rule="Rule two."))
    assert r.status_code == 201 and r.json()["superseded_versions"] == ["1.0"]
    assert versions(client, "SOP-09") == {"1.0": ("superseded", 1), "2.0": ("current", 1)}


def test_uploaded_text_is_searchable_and_old_version_is_not_current(client):
    hits = client.app.state.retriever.hybrid.search("Rule two", k=5, status="current")
    ids = [c["chunk_id"] for c, _ in hits]
    assert "SOP-09-v2.0-1.1" in ids and "SOP-09-v1.0-1.1" not in ids


def test_non_pdf_is_rejected_with_error_envelope(client):
    r = upload(client, b"not a pdf", name="x.pdf")
    assert r.status_code == 422
    assert set(r.json()) == {"code", "message", "request_id"}


def test_pdf_in_unknown_format_is_rejected(client):
    doc = pymupdf.open()
    doc.new_page().insert_text((50, 72), "Just some free text\nwith no clause numbers", fontsize=9)
    data = doc.tobytes()
    doc.close()
    r = upload(client, data, name="free.pdf")
    assert r.status_code == 422 and "not recognised" in r.json()["message"]