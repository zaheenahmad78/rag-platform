import { useState } from "react";

const API_BASE = "http://127.0.0.1:8000";

function App() {
  const [tenantId, setTenantId] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [file, setFile] = useState(null);
  const [query, setQuery] = useState("");
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState([]);
  const [hasData, setHasData] = useState(null);
  const [uploadMsg, setUploadMsg] = useState("");
  const [loading, setLoading] = useState(false);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!tenantId || !apiKey || !file) {
      setUploadMsg("Tenant ID, API Key, aur file teeno chahiye.");
      return;
    }
    setLoading(true);
    setUploadMsg("");
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await fetch(`${API_BASE}/api/v1/documents/upload/${tenantId}`, {
        method: "POST",
        headers: { "x-api-key": apiKey },
        body: form,
      });
      const data = await res.json();
      if (res.ok) {
        setUploadMsg(`✅ ${data.filename} uploaded (${data.chunks_indexed} chunks)`);
      } else {
        setUploadMsg(`❌ ${data.detail || "Upload failed"}`);
      }
    } catch (err) {
      setUploadMsg(`❌ ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleAsk = async (e) => {
    e.preventDefault();
    if (!tenantId || !apiKey || !query) return;
    setLoading(true);
    setAnswer("");
    setSources([]);
    setHasData(null);
    try {
      const res = await fetch(`${API_BASE}/api/v1/query/${tenantId}`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "x-api-key": apiKey,
        },
        body: JSON.stringify({ query }),
      });
      const data = await res.json();
      if (res.ok) {
        setAnswer(data.answer || "");
        setSources(data.sources || []);
        setHasData(data.has_relevant_data);
      } else {
        setAnswer(`Error: ${data.detail || "Query failed"}`);
      }
    } catch (err) {
      setAnswer(`Error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ maxWidth: 900, margin: "2rem auto", fontFamily: "system-ui", padding: "0 1rem" }}>
      <h1>🧠 Multi-Tenant RAG Platform</h1>
      <p style={{ color: "#666" }}>Upload documents &amp; ask questions with source citations</p>

      {/* Credentials */}
      <div style={{ background: "#f5f5f5", padding: "1rem", borderRadius: 8, marginBottom: "1rem" }}>
        <h3>1. Credentials</h3>
        <input
          placeholder="Tenant ID"
          value={tenantId}
          onChange={(e) => setTenantId(e.target.value)}
          style={{ width: "100%", padding: 8, marginBottom: 8 }}
        />
        <input
          placeholder="API Key"
          value={apiKey}
          onChange={(e) => setApiKey(e.target.value)}
          style={{ width: "100%", padding: 8 }}
        />
      </div>

      {/* Upload */}
      <div style={{ background: "#f5f5f5", padding: "1rem", borderRadius: 8, marginBottom: "1rem" }}>
        <h3>2. Upload Document</h3>
        <form onSubmit={handleUpload} style={{ display: "flex", gap: 8 }}>
          <input type="file" onChange={(e) => setFile(e.target.files[0])} accept=".txt,.pdf" />
          <button type="submit" disabled={loading}>Upload</button>
        </form>
        {uploadMsg && <p style={{ marginTop: 8 }}>{uploadMsg}</p>}
      </div>

      {/* Query */}
      <div style={{ background: "#f5f5f5", padding: "1rem", borderRadius: 8 }}>
        <h3>3. Ask a Question</h3>
        <form onSubmit={handleAsk} style={{ display: "flex", gap: 8 }}>
          <input
            placeholder="e.g. What is RAG?"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            style={{ flex: 1, padding: 8 }}
          />
          <button type="submit" disabled={loading}>Ask</button>
        </form>

        {answer && (
          <div style={{ marginTop: 16, padding: 12, background: "#fff", borderRadius: 8 }}>
            <strong>Answer:</strong>
            <pre style={{ whiteSpace: "pre-wrap", marginTop: 8 }}>{answer}</pre>
            <div style={{ marginTop: 8 }}>
              {hasData === true && <span style={{ color: "green" }}>✅ has_relevant_data: true</span>}
              {hasData === false && <span style={{ color: "orange" }}>⚠️ has_relevant_data: false (I don't know)</span>}
            </div>
          </div>
        )}

        {sources.length > 0 && (
          <div style={{ marginTop: 16 }}>
            <strong>Sources:</strong>
            {sources.map((s, i) => (
              <div key={i} style={{ border: "1px solid #ddd", padding: 8, marginTop: 8, borderRadius: 8 }}>
                <div><strong>{s.filename}</strong> (chunk {s.chunk_index}, score: {s.score})</div>
                <div style={{ fontSize: 13, color: "#555", marginTop: 4 }}>{s.text.slice(0, 300)}...</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default App;