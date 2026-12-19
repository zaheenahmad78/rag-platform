from fastapi import FastAPI, HTTPException, UploadFile, File, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import os
import io
import uuid
import re
import sqlite3
import numpy as np
from datetime import datetime, timedelta
from pypdf import PdfReader
from fastembed import TextEmbedding
import chromadb

try:
    from openai import OpenAI
except Exception:
    OpenAI = None

app = FastAPI(
    title="Multi-Tenant RAG Platform",
    description="Production-ready RAG with tenant isolation, citations, security & hybrid guardrail",
    version="2.8.1"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============= Config =============
CHUNK_SIZE = 500
CHUNK_OVERLAP = 100
TOP_K = 4
SIMILARITY_THRESHOLD = 0.25
EMBED_MODEL_NAME = "BAAI/bge-small-en-v1.5"  # fastembed compatible (384 dims)
DB_PATH = "rag_platform.db"

STOPWORDS = {
    "what", "is", "the", "a", "an", "of", "in", "to", "for", "and", "or",
    "how", "does", "do", "are", "who", "why", "where", "when", "which",
    "can", "you", "tell", "me", "about", "on", "with", "it", "this", "that",
    "be", "by", "from", "as", "at", "was", "were", "has", "have", "had"
}

# ============= SQLite Setup =============
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tenants (
            id TEXT PRIMARY KEY,
            name TEXT,
            namespace TEXT UNIQUE,
            api_key TEXT,
            plan TEXT,
            rate_limit INTEGER,
            created_at TEXT,
            is_active INTEGER
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY,
            tenant_id TEXT,
            filename TEXT,
            file_size INTEGER,
            file_type TEXT,
            status TEXT,
            uploaded_at TEXT,
            num_chunks INTEGER
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS usage_metrics (
            tenant_id TEXT PRIMARY KEY,
            documents INTEGER DEFAULT 0,
            queries INTEGER DEFAULT 0,
            storage_bytes INTEGER DEFAULT 0,
            last_reset TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    try:
        cursor.execute("ALTER TABLE usage_metrics ADD COLUMN last_reset TEXT")
    except sqlite3.OperationalError:
        pass
    cursor.execute("UPDATE usage_metrics SET last_reset = ? WHERE last_reset IS NULL", (datetime.now().isoformat(),))
    conn.commit()
    conn.close()

init_db()

# ============= Embedding Model (Lazy loaded for low RAM) =============
embedder = None

def get_embedder():
    global embedder
    if embedder is None:
        print("Loading fastembed model...")
        embedder = TextEmbedding(model_name=EMBED_MODEL_NAME)
        print("Fastembed model ready.")
    return embedder

# ============= ChromaDB =============
chroma_client = chromadb.PersistentClient(path="./chroma_data")

def get_collection(tenant_id: str):
    return chroma_client.get_or_create_collection(
        name=f"tenant_{tenant_id}",
        metadata={"hnsw:space": "cosine"}
    )

# ============= LLM Helper =============
def get_llm_client():
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or OpenAI is None:
        return None
    try:
        return OpenAI(api_key=api_key)
    except Exception:
        return None

def generate_answer(question: str, context_chunks: List[dict]) -> str:
    context_text = "\n\n".join(
        f"[Source {i+1} - {c['filename']}]\n{c['text']}"
        for i, c in enumerate(context_chunks)
    )
    system_prompt = (
        "You are a document Q&A assistant. Answer ONLY using the provided context. "
        "Never use outside knowledge. If the context does not contain the answer, "
        "say exactly: 'No relevant information found in the documents.'"
    )
    client = get_llm_client()
    if client:
        try:
            resp = client.chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-3.5-turbo"),
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Context:\n{context_text}\n\nQuestion: {question}"}
                ],
                temperature=0.0,
            )
            return resp.choices[0].message.content.strip()
        except Exception as e:
            print("LLM error:", e)

    # Extractive fallback: include full retrieved chunks (max 500 chars each)
    parts = []
    for c in context_chunks[:3]:
        parts.append(f"[{c['filename']}] {c['text']}")
    return "Based on retrieved documents:\n\n" + "\n\n".join(parts)

def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    chunks = []
    step = max(1, size - overlap)
    for i in range(0, len(text), step):
        chunk = text[i:i + size]
        if chunk.strip():
            chunks.append(chunk.strip())
    return chunks

def extract_pdf_text(content: bytes) -> str:
    reader = PdfReader(io.BytesIO(content))
    return "\n".join(page.extract_text() or "" for page in reader.pages)

def keyword_overlap(query: str, text: str) -> int:
    q_words = [w for w in re.findall(r"[a-zA-Z0-9]+", query.lower()) if w not in STOPWORDS and len(w) > 2]
    t_lower = text.lower()
    return sum(1 for w in q_words if w in t_lower)

# ============= Pydantic Models =============
class TenantCreate(BaseModel):
    name: str
    namespace: str
    plan: str = "free"

class TenantResponse(BaseModel):
    id: str
    name: str
    namespace: str
    api_key: str
    plan: str
    rate_limit: int
    created_at: str

class QueryRequest(BaseModel):
    query: str
    limit: int = TOP_K

class QueryResponse(BaseModel):
    answer: str
    sources: List[dict]
    tenant_id: str
    has_relevant_data: bool = True

# ============= Root =============
@app.get("/")
async def root():
    return {"message": "Multi-Tenant RAG Platform (Real RAG)", "status": "running", "version": "2.8.1", "docs": "/docs"}

# ============= Health (GET + HEAD for uptime monitors) =============
@app.api_route("/health", methods=["GET", "HEAD"])
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

# ============= Tenant Endpoints =============
@app.post("/api/v1/tenants/", response_model=TenantResponse)
async def create_tenant(tenant_data: TenantCreate):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM tenants WHERE namespace = ?", (tenant_data.namespace,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="Namespace already exists")

    api_key = f"tk_{uuid.uuid4().hex[:32]}"
    plan_limits = {"free": 100, "pro": 1000, "enterprise": 10000}
    tenant_id = str(uuid.uuid4())
    created_at = datetime.now().isoformat()
    
    cursor.execute("""
        INSERT INTO tenants (id, name, namespace, api_key, plan, rate_limit, created_at, is_active)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (tenant_id, tenant_data.name, tenant_data.namespace, api_key, tenant_data.plan, plan_limits.get(tenant_data.plan, 100), created_at, 1))
    cursor.execute("INSERT INTO usage_metrics (tenant_id, last_reset) VALUES (?, ?)", (tenant_id, created_at))
    conn.commit()
    conn.close()

    get_collection(tenant_id)
    return {
        "id": tenant_id, "name": tenant_data.name, "namespace": tenant_data.namespace,
        "api_key": api_key, "plan": tenant_data.plan, "rate_limit": plan_limits.get(tenant_data.plan, 100),
        "created_at": created_at
    }

@app.get("/api/v1/tenants/")
async def list_tenants():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, namespace, plan, rate_limit, created_at, is_active FROM tenants")
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows

@app.get("/api/v1/tenants/{tenant_id}")
async def get_tenant(tenant_id: str):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, namespace, plan, rate_limit, created_at, is_active FROM tenants WHERE id = ?", (tenant_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return dict(row)

@app.delete("/api/v1/tenants/{tenant_id}")
async def delete_tenant(tenant_id: str, x_api_key: Optional[str] = Header(None)):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tenants WHERE id = ?", (tenant_id,))
    tenant = cursor.fetchone()
    if not tenant:
        conn.close()
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not x_api_key or x_api_key != tenant["api_key"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Invalid or missing API key")
    
    cursor.execute("DELETE FROM tenants WHERE id = ?", (tenant_id,))
    cursor.execute("DELETE FROM documents WHERE tenant_id = ?", (tenant_id,))
    cursor.execute("DELETE FROM usage_metrics WHERE tenant_id = ?", (tenant_id,))
    conn.commit()
    conn.close()

    try:
        chroma_client.delete_collection(name=f"tenant_{tenant_id}")
    except Exception:
        pass
    return {"status": "success", "message": "Tenant deleted"}

# ============= Document Endpoints =============
@app.post("/api/v1/documents/upload/{tenant_id}")
async def upload_document(
    tenant_id: str,
    file: UploadFile = File(...),
    x_api_key: Optional[str] = Header(None)
):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tenants WHERE id = ?", (tenant_id,))
    tenant = cursor.fetchone()
    if not tenant:
        conn.close()
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not x_api_key or x_api_key != tenant["api_key"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Invalid or missing API key")
    if not tenant["is_active"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Tenant is inactive")

    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        conn.close()
        raise HTTPException(status_code=413, detail="File too large. Max 10MB")

    doc_id = str(uuid.uuid4())
    filename = file.filename or "unknown.txt"

    if filename.lower().endswith(".txt"):
        try:
            text = content.decode("utf-8")
        except Exception:
            text = content.decode("latin-1", errors="ignore")
    elif filename.lower().endswith(".pdf"):
        try:
            text = extract_pdf_text(content)
        except Exception as e:
            conn.close()
            raise HTTPException(status_code=400, detail=f"PDF extraction failed: {e}")
    else:
        conn.close()
        raise HTTPException(status_code=400, detail="Only .txt and .pdf supported")

    if not text.strip():
        conn.close()
        raise HTTPException(status_code=400, detail="No extractable text in file")

    chunks = chunk_text(text)
    emb = get_embedder()
    embeddings = [e.tolist() for e in emb.embed(chunks)]
    
    collection = get_collection(tenant_id)
    ids = [f"{doc_id}_chunk_{i}" for i in range(len(chunks))]
    metadatas = [{"doc_id": doc_id, "filename": filename, "chunk_index": i} for i in range(len(chunks))]
    collection.add(documents=chunks, embeddings=embeddings, ids=ids, metadatas=metadatas)

    uploaded_at = datetime.now().isoformat()
    cursor.execute("""
        INSERT INTO documents (id, tenant_id, filename, file_size, file_type, status, uploaded_at, num_chunks)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (doc_id, tenant_id, filename, len(content), filename.split(".")[-1] if "." in filename else "unknown", "ready", uploaded_at, len(chunks)))
    
    cursor.execute("""
        UPDATE usage_metrics SET documents = documents + 1, storage_bytes = storage_bytes + ?
        WHERE tenant_id = ?
    """, (len(content), tenant_id))
    conn.commit()
    conn.close()

    return {
        "status": "success", "doc_id": doc_id, "filename": filename,
        "file_size": len(content), "chunks_indexed": len(chunks),
        "message": "Document uploaded, chunked, embedded and indexed"
    }

@app.get("/api/v1/documents/{tenant_id}")
async def list_documents(tenant_id: str, x_api_key: Optional[str] = Header(None)):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tenants WHERE id = ?", (tenant_id,))
    tenant = cursor.fetchone()
    if not tenant:
        conn.close()
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not x_api_key or x_api_key != tenant["api_key"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Invalid or missing API key")
    cursor.execute("SELECT * FROM documents WHERE tenant_id = ?", (tenant_id,))
    docs = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return docs

@app.delete("/api/v1/documents/{tenant_id}/{doc_id}")
async def delete_document(tenant_id: str, doc_id: str, x_api_key: Optional[str] = Header(None)):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tenants WHERE id = ?", (tenant_id,))
    tenant = cursor.fetchone()
    if not tenant:
        conn.close()
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not x_api_key or x_api_key != tenant["api_key"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Invalid or missing API key")
    
    cursor.execute("SELECT id FROM documents WHERE id = ? AND tenant_id = ?", (doc_id, tenant_id))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Document not found")

    cursor.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    conn.commit()
    conn.close()

    try:
        collection = get_collection(tenant_id)
        collection.delete(where={"doc_id": doc_id})
    except Exception:
        pass
    return {"status": "success", "message": "Document deleted"}

# ============= Query Endpoint =============
@app.post("/api/v1/query/{tenant_id}", response_model=QueryResponse)
async def query_documents(
    tenant_id: str,
    request: QueryRequest,
    x_api_key: Optional[str] = Header(None)
):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tenants WHERE id = ?", (tenant_id,))
    tenant = cursor.fetchone()
    if not tenant:
        conn.close()
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not x_api_key or x_api_key != tenant["api_key"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Invalid or missing API key")

    # ===== Rate limit with hourly reset =====
    cursor.execute("SELECT queries, last_reset FROM usage_metrics WHERE tenant_id = ?", (tenant_id,))
    usage_row = cursor.fetchone()
    now = datetime.now()
    if usage_row and usage_row["last_reset"]:
        try:
            last_reset = datetime.fromisoformat(usage_row["last_reset"])
        except Exception:
            last_reset = now
        if now - last_reset >= timedelta(hours=1):
            cursor.execute("UPDATE usage_metrics SET queries = 0, last_reset = ? WHERE tenant_id = ?", (now.isoformat(), tenant_id))
            conn.commit()
            queries_made = 0
        else:
            queries_made = usage_row["queries"]
    else:
        queries_made = 0
        cursor.execute("UPDATE usage_metrics SET last_reset = ? WHERE tenant_id = ?", (now.isoformat(), tenant_id))
        conn.commit()

    rate_limit = tenant["rate_limit"]
    if queries_made >= rate_limit:
        conn.close()
        raise HTTPException(status_code=429, detail=f"Rate limit exceeded. Max {rate_limit} queries per hour")

    cursor.execute("UPDATE usage_metrics SET queries = queries + 1 WHERE tenant_id = ?", (tenant_id,))
    conn.commit()

    cursor.execute("SELECT id FROM documents WHERE tenant_id = ?", (tenant_id,))
    docs = cursor.fetchall()
    if not docs:
        conn.close()
        return QueryResponse(answer="No documents found for this tenant.", sources=[], tenant_id=tenant_id, has_relevant_data=False)
    conn.close()

    emb = get_embedder()
    q_emb = next(emb.embed([request.query])).tolist()
    
    collection = get_collection(tenant_id)
    try:
        results = collection.query(query_embeddings=[q_emb], n_results=request.limit)
    except Exception:
        results = {"documents": [[]], "metadatas": [[]], "distances": [[]]}

    chunks = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    dists = results.get("distances", [[]])[0]

    if not chunks:
        return QueryResponse(answer="No relevant information found in the documents.", sources=[], tenant_id=tenant_id, has_relevant_data=False)

    scored = []
    for text, meta, dist in zip(chunks, metas, dists):
        sim = 1.0 - float(dist)
        kw_hits = keyword_overlap(request.query, text)
        scored.append({
            "text": text,
            "filename": meta.get("filename", "unknown"),
            "doc_id": meta.get("doc_id"),
            "chunk_index": meta.get("chunk_index"),
            "score": round(sim, 4),
            "keyword_hits": kw_hits
        })

    scored.sort(key=lambda x: x["score"], reverse=True)
    top = scored[0]
    top_score = top["score"]
    top_kw = top["keyword_hits"]
    print(f"DEBUG: Query='{request.query}' -> Top Score={top_score}, KeywordHits={top_kw}")

    if top_score < SIMILARITY_THRESHOLD or top_kw == 0:
        return QueryResponse(answer="No relevant information found in the documents.", sources=[], tenant_id=tenant_id, has_relevant_data=False)

    relevant = [
        {k: v for k, v in c.items() if k != "keyword_hits"}
        for c in scored
        if c["score"] >= SIMILARITY_THRESHOLD and c["keyword_hits"] > 0
    ]
    answer = generate_answer(request.query, relevant)

    return QueryResponse(answer=answer, sources=relevant, tenant_id=tenant_id, has_relevant_data=True)

# ============= Metrics Endpoints =============
@app.get("/api/v1/metrics/all")
async def get_all_metrics():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("""
        SELECT t.id, t.name, t.plan, t.rate_limit, m.documents, m.queries, m.storage_bytes, m.last_reset
        FROM tenants t JOIN usage_metrics m ON t.id = m.tenant_id
    """)
    rows = cursor.fetchall()
    conn.close()
    return [
        {
            "tenant_id": r["id"], "tenant_name": r["name"],
            "documents_uploaded": r["documents"], "queries_made": r["queries"],
            "storage_used_mb": round(r["storage_bytes"] / (1024 * 1024), 2),
            "rate_limit_per_hour": r["rate_limit"],
            "queries_remaining": max(0, r["rate_limit"] - r["queries"]),
            "last_reset": r["last_reset"],
        } for r in rows
    ]

@app.get("/api/v1/metrics/{tenant_id}")
async def get_usage_metrics(tenant_id: str, x_api_key: Optional[str] = Header(None)):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tenants WHERE id = ?", (tenant_id,))
    tenant = cursor.fetchone()
    if not tenant:
        conn.close()
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not x_api_key or x_api_key != tenant["api_key"]:
        conn.close()
        raise HTTPException(status_code=403, detail="Invalid or missing API key")

    cursor.execute("""
        SELECT t.id, t.name, t.plan, t.rate_limit, m.documents, m.queries, m.storage_bytes, m.last_reset
        FROM tenants t JOIN usage_metrics m ON t.id = m.tenant_id
        WHERE t.id = ?
    """, (tenant_id,))
    row = cursor.fetchone()
    conn.close()
    return {
        "tenant_id": row["id"],
        "tenant_name": row["name"],
        "documents_uploaded": row["documents"],
        "queries_made": row["queries"],
        "storage_used_mb": round(row["storage_bytes"] / (1024 * 1024), 2),
        "rate_limit_per_hour": row["rate_limit"],
        "queries_remaining": max(0, row["rate_limit"] - row["queries"]),
        "last_reset": row["last_reset"],
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)