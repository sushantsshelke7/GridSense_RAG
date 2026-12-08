import React, { useEffect, useState } from "react";

const API_BASE = (import.meta.env.VITE_API_BASE || "").replace(/\/$/, "");

const PRESETS = [
  { label: "Load shedding notice (multi-doc)", q: "How early must load shedding be announced?" },
  { label: "SOP-02 version trap", q: "How long is the target time to restore supply after a feeder trip?" },
  { label: "Fallen wire hazard", q: "How far should people stay away from a fallen wire?" },
  { label: "Unanswerable (should refuse)", q: "How often should substations be repainted?" }
];

const EVAL_ROWS = [
  { set: "dev (24 + 8)", role: "Development (tuned on)", ans: "24/24", any: "24/24", all: "22/24", refus: "8/8 (1.00)", acc: "1.000", hit3: "1.00", hit5: "1.00", mrr: "0.95" },
  { set: "held-out 1 (8 + 6)", role: "Development (seen)", ans: "8/8", any: "8/8", all: "6/8", refus: "6/6 (1.00)", acc: "1.000", hit3: "0.88", hit5: "1.00", mrr: "0.88" },
  { set: "held-out 2 (8 + 5)", role: "Development (seen)", ans: "8/8", any: "8/8", all: "8/8", refus: "5/5 (1.00)", acc: "1.000", hit3: "1.00", hit5: "1.00", mrr: "0.88" },
  { set: "held-out 3 (8 + 6)", role: "CLEAN (unseen)", ans: "4/8", any: "3/4", all: "2/4", refus: "6/6 (1.00)", acc: "0.714", hit3: "0.62", hit5: "0.75", mrr: "0.50", clean: true }
];

function url(path) {
  return `${API_BASE}${path}`;
}

export default function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem("gs_jwt") || "");
  const [tab, setTab] = useState("ask");
  const [health, setHealth] = useState(null);
  const [ready, setReady] = useState(null);
  const [modelInfo, setModelInfo] = useState(null);

  const [question, setQuestion] = useState(PRESETS[0].q);
  const [useStream, setUseStream] = useState(true);
  const [loading, setLoading] = useState(false);
  const [stages, setStages] = useState([]);
  const [result, setResult] = useState(null);
  const [askError, setAskError] = useState("");

  const [docs, setDocs] = useState([]);
  const [docsError, setDocsError] = useState("");
  const [uploadFile, setUploadFile] = useState(null);
  const [uploadMsg, setUploadMsg] = useState("");

  useEffect(() => {
    sessionStorage.setItem("gs_jwt", token);
  }, [token]);

  async function refreshStatus(authToken = token) {
    try {
      const h = await fetch(url("/health"));
      setHealth(h.ok);
    } catch {
      setHealth(false);
    }
    try {
      const r = await fetch(url("/ready"));
      setReady(r.ok);
    } catch {
      setReady(false);
    }
    if (!authToken.trim()) {
      setModelInfo(null);
      return;
    }
    try {
      const m = await fetch(url("/model-info"), {
        headers: { Authorization: `Bearer ${authToken.trim()}` }
      });
      setModelInfo(m.ok ? await m.json() : null);
    } catch {
      setModelInfo(null);
    }
  }

  useEffect(() => {
    refreshStatus(token);
  }, [token]);

  async function loadDocuments() {
    setDocsError("");
    if (!token.trim()) {
      setDocsError("Paste an engineer or admin JWT token above first.");
      return;
    }
    try {
      const res = await fetch(url("/api/v1/documents"), {
        headers: { Authorization: `Bearer ${token.trim()}` }
      });
      const data = await res.json();
      if (!res.ok) {
        setDocsError(`${data.code || res.status}: ${data.message || "failed to load documents"}`);
        return;
      }
      setDocs(Array.isArray(data) ? data : (data.items || []));
    } catch (e) {
      setDocsError(String(e));
    }
  }

  useEffect(() => {
    if (tab === "docs" && token.trim()) {
      loadDocuments();
    }
  }, [tab]);

  async function handleAsk(e) {
    e.preventDefault();
    setAskError("");
    setResult(null);
    setStages([]);
    if (!token.trim()) {
      setAskError("Paste an engineer or operator JWT token first.");
      return;
    }
    setLoading(true);
    try {
      if (!useStream) {
        const res = await fetch(url("/api/v1/ask"), {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token.trim()}`
          },
          body: JSON.stringify({ question })
        });
        const data = await res.json();
        if (!res.ok) {
          setAskError(`${data.code || res.status}: ${data.message || "request failed"} (request_id=${data.request_id || "?"})`);
        } else {
          setResult(data);
        }
        return;
      }

      const qs = new URLSearchParams({ question });
      const res = await fetch(url(`/api/v1/ask/stream?${qs}`), {
        headers: { Authorization: `Bearer ${token.trim()}` }
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        setAskError(`${data.code || res.status}: ${data.message || "stream failed"}`);
        return;
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const parts = buf.split("\n\n");
        buf = parts.pop() || "";
        for (const block of parts) {
          let ev = "message";
          let dataLine = "";
          for (const line of block.split("\n")) {
            if (line.startsWith("event:")) ev = line.slice(6).trim();
            if (line.startsWith("data:")) dataLine += line.slice(5).trim();
          }
          if (!dataLine) continue;
          const payload = JSON.parse(dataLine);
          if (ev === "stage") {
            setStages((prev) => [...prev, payload.stage]);
          } else if (ev === "answer") {
            setResult(payload);
          } else if (ev === "error") {
            setAskError(`${payload.code}: ${payload.message} (request_id=${payload.request_id})`);
          }
        }
      }
    } catch (err) {
      setAskError(String(err));
    } finally {
      setLoading(false);
    }
  }

  async function handleUpload(e) {
    e.preventDefault();
    setUploadMsg("");
    if (!uploadFile) return;
    if (!token.trim()) {
      setUploadMsg("Error: Paste an admin JWT token first.");
      return;
    }
    const form = new FormData();
    form.append("file", uploadFile);
    try {
      const res = await fetch(url("/api/v1/documents"), {
        method: "POST",
        headers: { Authorization: `Bearer ${token.trim()}` },
        body: form
      });
      const data = await res.json();
      if (!res.ok) {
        setUploadMsg(`Error ${res.status} (${data.code}): ${data.message}`);
        return;
      }
      setUploadMsg(
        `Ingested ${data.doc_id} v${data.version} (${data.status}, ${data.chunks} chunks, replaced=${data.replaced}, superseded=${JSON.stringify(data.superseded_versions)})`
      );
      loadDocuments();
      refreshStatus();
    } catch (err) {
      setUploadMsg(`Error: ${String(err)}`);
    }
  }

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <h1>GridSense Knowledge RAG</h1>
          <p>Cited SOP / Guide / Standard assistant — verified &amp; fail-closed</p>
        </div>
        <div className="status-row">
          <span className={`pill ${health ? "ok" : "err"}`}>
            <span className="dot" /> /health {health ? "ok" : "down"}
          </span>
          <span className={`pill ${ready ? "ok" : "warn"}`}>
            <span className="dot" /> /ready {ready ? "ready" : "loading"}
          </span>
          {modelInfo && (
            <>
              <span className="pill">{modelInfo.llm}</span>
              <span className="pill">{modelInfo.chunks} chunks</span>
              <span className="pill">{modelInfo.index_version}</span>
            </>
          )}
        </div>
      </header>

      <div className="auth-bar">
        <label htmlFor="jwt">Bearer JWT:</label>
        <input
          id="jwt"
          type="password"
          value={token}
          onChange={(e) => setToken(e.target.value)}
          placeholder="Paste JWT token (operator / engineer / admin)"
        />
        <span className="hint">
          Mint token: <code>.\.venv\Scripts\python.exe scripts\09_make_token.py engineer</code>
        </span>
      </div>

      <nav className="tabs">
        <button className={`tab ${tab === "ask" ? "active" : ""}`} onClick={() => setTab("ask")}>
          Ask &amp; Stream
        </button>
        <button className={`tab ${tab === "docs" ? "active" : ""}`} onClick={() => setTab("docs")}>
          Documents &amp; Upload
        </button>
        <button className={`tab ${tab === "eval" ? "active" : ""}`} onClick={() => setTab("eval")}>
          Final Scores &amp; Model
        </button>
      </nav>

      {tab === "ask" && (
        <section className="card">
          <h2>Ask a GridSense Question</h2>
          <form className="ask-form" onSubmit={handleAsk}>
            <div className="ask-row">
              <input
                className="ask-input"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                minLength={3}
                maxLength={1000}
                placeholder="Ask about GridSense SOPs, standards, or maintenance guides..."
                required
              />
              <button className="btn" type="submit" disabled={loading}>
                {loading ? "Running..." : useStream ? "Ask (SSE Stream)" : "Ask (POST)"}
              </button>
            </div>
            <div className="presets">
              <span className="hint">Presets:</span>
              {PRESETS.map((p) => (
                <button
                  key={p.label}
                  type="button"
                  className="chip"
                  onClick={() => setQuestion(p.q)}
                >
                  {p.label}
                </button>
              ))}
              <label className="hint" style={{ marginLeft: "auto", display: "flex", gap: 6, alignItems: "center" }}>
                <input type="checkbox" checked={useStream} onChange={(e) => setUseStream(e.target.checked)} />
                Stream stages (SSE)
              </label>
            </div>
          </form>

          {stages.length > 0 && (
            <div className="stages">
              {stages.map((s, i) => (
                <span key={`${s}-${i}`} className={`stage-item ${loading && i === stages.length - 1 ? "live" : ""}`}>
                  {i + 1}. {s}
                </span>
              ))}
            </div>
          )}

          {askError && <div className="error-box">{askError}</div>}

          {result && (
            <div className={`answer-box ${result.refused ? "refused" : ""}`}>
              <p className="answer-text">{result.answer}</p>
              <div className="meta-row">
                <span className="meta-tag">{result.refused ? "REFUSED" : "VERIFIED"}</span>
                <span className="meta-tag">zone={result.zone}</span>
                <span className="meta-tag">
                  score={result.top_score === null ? "null" : result.top_score.toFixed(2)}
                </span>
                <span className="meta-tag">llm={result.llm}</span>
                <span className="meta-tag">{result.index_version}</span>
                {result.notes?.length > 0 && <span className="meta-tag">notes={result.notes.join("; ")}</span>}
              </div>

              {result.citations?.length > 0 && (
                <div className="citations">
                  {result.citations.map((c) => (
                    <div key={`${c.n}-${c.chunk_id}`} className="cite-card">
                      <div className="cite-head">
                        [{c.n}] {c.doc_id} v{c.version} ({c.status}) — Clause {c.clause} | {c.section} | p.{c.page}
                      </div>
                      <div className="cite-body">{c.text}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </section>
      )}

      {tab === "docs" && (
        <section className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
            <h2 style={{ margin: 0 }}>Indexed Documents</h2>
            <button className="btn secondary" type="button" onClick={loadDocuments}>
              Refresh
            </button>
          </div>
          {docsError && <div className="error-box">{docsError}</div>}
          {docs.length > 0 && (
            <table>
              <thead>
                <tr>
                  <th>Doc ID</th>
                  <th>Title</th>
                  <th>Version</th>
                  <th>Status</th>
                  <th>Effective</th>
                  <th>Chunks</th>
                  <th>Source</th>
                </tr>
              </thead>
              <tbody>
                {docs.map((d) => (
                  <tr key={`${d.doc_id}-${d.version}`}>
                    <td style={{ fontFamily: "var(--mono)" }}>{d.doc_id}</td>
                    <td>{d.title}</td>
                    <td style={{ fontFamily: "var(--mono)" }}>{d.version}</td>
                    <td><span className={`badge ${d.status}`}>{d.status}</span></td>
                    <td style={{ fontFamily: "var(--mono)" }}>{d.effective_date}</td>
                    <td>{d.chunks}</td>
                    <td style={{ fontFamily: "var(--mono)", fontSize: 12 }}>{d.source_file}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          <h2 style={{ marginTop: 20 }}>Upload PDF (admin role only)</h2>
          <form className="ask-row" onSubmit={handleUpload}>
            <input type="file" accept="application/pdf,.pdf" onChange={(e) => setUploadFile(e.target.files?.[0] || null)} />
            <button className="btn" type="submit" disabled={!uploadFile}>Upload &amp; Re-index</button>
          </form>
          {uploadMsg && <p className="hint" style={{ marginTop: 10 }}>{uploadMsg}</p>}
        </section>
      )}

      {tab === "eval" && (
        <section className="card">
          <h2>Final Verified Scores (73 Questions, Groq openai/gpt-oss-120b, 0 LLM Errors)</h2>
          <table>
            <thead>
              <tr>
                <th>Set</th>
                <th>Role</th>
                <th>Answered</th>
                <th>Any Gold</th>
                <th>All Gold</th>
                <th>Refusal Acc</th>
                <th>Behaviour Acc</th>
                <th>Hit@3</th>
                <th>Hit@5</th>
                <th>MRR@3</th>
              </tr>
            </thead>
            <tbody>
              {EVAL_ROWS.map((r) => (
                <tr key={r.set}>
                  <td style={{ fontFamily: "var(--mono)" }}>{r.set}</td>
                  <td><span className={`badge ${r.clean ? "clean" : ""}`}>{r.role}</span></td>
                  <td>{r.ans}</td>
                  <td>{r.any}</td>
                  <td>{r.all}</td>
                  <td>{r.refus}</td>
                  <td><strong>{r.acc}</strong></td>
                  <td>{r.hit3}</td>
                  <td>{r.hit5}</td>
                  <td>{r.mrr}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="hint" style={{ marginTop: 12 }}>
            Combined across all 73 questions: <strong>69/73 = 0.945</strong> behaviour accuracy,{" "}
            <strong>25/25 = 1.00</strong> refusal accuracy on unanswerables, <strong>58/58</strong> offline pytest cases passing.
            Only <code>held-out 3</code> was never used for tuning and is the clean generalization benchmark.
          </p>
        </section>
      )}
    </div>
  );
}
