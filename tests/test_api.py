import os
os.environ["LLM_API_KEY"] = ""
import jwt
import pytest
from fastapi.testclient import TestClient

os.environ["JWT_SECRET"] = "test-secret-not-for-production"

from app.main import app  # noqa: E402  (imported after the env var is set)


def token(role: str) -> dict:
    t = jwt.encode({"sub": "tester", "role": role}, os.environ["JWT_SECRET"], algorithm="HS256")
    return {"Authorization": f"Bearer {t}"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:    # the `with` runs the lifespan (loads models once)
        yield c


def test_health_is_public(client):
    assert client.get("/health").status_code == 200


def test_ready_when_loaded(client):
    assert client.get("/ready").status_code == 200


def test_ask_requires_token(client):
    r = client.post("/api/v1/ask", json={"question": "How early must load shedding be announced?"})
    assert r.status_code == 401
    assert set(r.json()) == {"code", "message", "request_id"}


def test_ask_rejects_wrong_role(client):
    r = client.post("/api/v1/ask", json={"question": "How early must load shedding be announced?"},
                    headers=token("admin"))
    assert r.status_code == 403


def test_ask_rejects_bad_input_with_envelope(client):
    r = client.post("/api/v1/ask", json={"question": "hi"}, headers=token("engineer"))
    assert r.status_code == 422
    body = r.json()
    assert body["code"] == "validation_error" and body["request_id"]


def test_ask_answers_with_citation(client):
    r = client.post("/api/v1/ask", json={"question": "How early must load shedding be announced?"},
                    headers=token("engineer"))
    assert r.status_code == 200
    body = r.json()
    assert not body["refused"]
    assert body["reason"] is None
    assert body["citations"] and body["index_version"].startswith("chunks-")
    c0 = body["citations"][0]
    assert {"document", "score", "snippet", "section", "page"} <= set(c0)


def test_ask_refuses_out_of_scope(client):
    r = client.post("/api/v1/ask", json={"question": "How often should substations be repainted?"},
                    headers=token("operator"))
    assert r.status_code == 200
    body = r.json()
    assert body["refused"] and body["reason"] and body["citations"] == []


def test_unknown_route_uses_envelope(client):
    r = client.get("/api/v1/nope")
    assert r.status_code == 404
    assert set(r.json()) == {"code", "message", "request_id"}


def test_documents_lists_both_sop02_versions(client):
    r = client.get("/api/v1/documents", headers=token("engineer"))
    assert r.status_code == 200
    items = r.json()["items"]
    sop02 = {d["version"]: d["status"] for d in items if d["doc_id"] == "SOP-02"}
    assert sop02 == {"1.0": "superseded", "2.0": "current"}
    assert all("effective" in d for d in items)


def test_model_info_and_index_info(client):
    assert client.get("/model-info").status_code == 401
    r1 = client.get("/model-info", headers=token("operator"))
    r2 = client.get("/index-info", headers=token("operator"))
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json() == r2.json()
    body = r1.json()
    assert body["chunks"] == 73 and body["llm"] == "FakeLLM"
    assert set(body["thresholds"]) == {"answer_at_or_above", "refuse_below"}


def test_metrics_exposes_counts_and_version(client):
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "knowledge_requests_total" in r.text
    assert "knowledge_info{" in r.text


def test_ui_root_served_when_built(client):
    from pathlib import Path
    if Path("ui/dist/index.html").is_file():
        r = client.get("/")
        assert r.status_code == 200
        assert "text/html" in r.headers["content-type"]