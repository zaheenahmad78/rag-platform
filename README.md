# 🧠 Multi-Tenant RAG Platform (FastAPI + React)

> Project history: first built in 2024, rebuilt in 2026 with per-tenant ChromaDB collections, a hybrid hallucination guardrail and an evaluation set.

A multi-tenant Retrieval-Augmented Generation (RAG) platform built with FastAPI (backend) and React/Vite (frontend). Upload `.txt`/`.pdf` files, ask questions, get answers with cited source chunks, and strict tenant isolation — with a built-in "I don't know" guardrail to prevent hallucinations.

## 🚀 Live Demo

- 🔗 **Base URL:** [https://rag-platform-awm3.onrender.com](https://rag-platform-awm3.onrender.com)
- 🧪 **Swagger UI:** [https://rag-platform-awm3.onrender.com/docs](https://rag-platform-awm3.onrender.com/docs)
- 🖥️ **Live Frontend:** [https://rag-platform-frontend-three.vercel.app](https://rag-platform-frontend-three.vercel.app)

*Try it: open the live frontend, click **Create demo tenant**, upload a `.txt` or `.pdf` file and ask a question. Ask something unrelated to see the "I don't know" guardrail.*

*Note: The backend is hosted on Render's free tier. The first request may take 50–60 seconds to wake up the instance.*

> ⚠️ **Render free tier note:** SQLite and ChromaDB use ephemeral storage on Render's free tier. Demo data (tenants, documents, embeddings) is temporary and resets on restart. For production, use a persistent disk or managed database.

## 🏗️ How It Works

1. **Create Tenant** — Each tenant gets a unique ID, namespace, and API key.
2. **Upload Document** — The document is split into chunks (500 chars, 100 overlap), embedded using `fastembed` (`BAAI/bge-small-en-v1.5`, 384-dim), and stored in ChromaDB under the tenant's isolated collection with cosine similarity.
3. **Query** — The system searches only within that tenant's collection, applies a **hybrid guardrail** (cosine similarity ≥ 0.25 **AND** keyword overlap > 0), and generates an answer from the retrieved context.
4. **Citations** — Every answer returns `sources` with filename, snippet, chunk index, and similarity score.
5. **"I don't know"** — If no relevant context passes the guardrail, it returns `"No relevant information found in the documents."` with `has_relevant_data: false`.

## ✨ Key Features

- 🔐 **Tenant Isolation:** Per-tenant ChromaDB collections and API key validation.
- 🔒 **Security:** API key enforced on upload, list, delete, query, and metrics endpoints; tenant list hides API keys.
- 📄 **Document Ingestion:** `.txt` and `.pdf` upload and indexing.
- 🤖 **RAG Querying:** `fastembed` (`BAAI/bge-small-en-v1.5`) + ChromaDB cosine similarity + optional OpenAI LLM with extractive fallback.
- 📎 **Source Citations:** Retrieved chunks with scores are returned on every answer.
- 🚫 **Hallucination Guardrail:** Hybrid similarity + keyword-overlap check prevents out-of-scope answers.
- 🗂️ **CRUD Operations:** Create/list/get/delete tenants and documents.
- 💾 **Persistence:** SQLite for metadata + ChromaDB persistent vectors (local / persistent disk).
- ⏱️ **Rate Limiting:** Per-tenant hourly rate limit by plan (free 100, pro 1000, enterprise 10000 queries per hour) with automatic reset.
- 🖥️ **React Frontend:** One-click demo tenant, upload + query UI with citations and guardrail indicator.
- 🧪 **Evaluation:** 20-question eval set (8 answerable + 12 unanswerable) → **20/20**, **100% retrieval hit rate**.
- 🐳 **Dockerized:** Dockerfile and `.dockerignore` included.

## 🛠️ Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Frontend** | React (Vite) — upload & query UI |
| **Backend** | FastAPI (Python 3.11+) |
| **Vector Database** | ChromaDB (cosine similarity) |
| **Embedding Model** | `BAAI/bge-small-en-v1.5` via `fastembed` |
| **LLM Integration** | OpenAI GPT-3.5/4 (optional) + extractive fallback |
| **Data Storage** | SQLite |
| **Deployment** | Render (backend) / Vercel (frontend) / Docker |

## 📋 Prerequisites

- Python 3.11+
- Node.js 18+ (for frontend)
- Git
- Docker (optional)
- OpenAI API Key (optional)

## 🔧 Backend Setup

### 1. Clone and install

```bash
git clone https://github.com/zaheenahmad78/rag-platform.git
cd rag-platform

python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

pip install -r requirements.txt
pip install chromadb
```

### 2. Configure (optional LLM)

The app works without any key and returns an extractive answer built from the retrieved chunks. To get LLM-written answers, set an OpenAI key:

```bash
# Windows (PowerShell): $env:OPENAI_API_KEY="sk-..."
export OPENAI_API_KEY=sk-...
export OPENAI_MODEL=gpt-3.5-turbo   # optional
```

### 3. Run the backend

```bash
uvicorn app.main:app --reload
```

Swagger UI: http://127.0.0.1:8000/docs

## 🖥️ Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

In development (`npm run dev`) the frontend calls `http://127.0.0.1:8000`. In a production build it calls the Render backend by default. To use another backend, set `VITE_API_URL` (for example in Vercel environment variables).

## 🐳 Run with Docker

```bash
docker build -t rag-platform .
docker run -p 8000:8000 rag-platform
```

## 🔌 API Usage

All document and query endpoints need the tenant's `x-api-key` header.

```bash
# 1. Create a tenant (returns id and api_key)
curl -X POST http://127.0.0.1:8000/api/v1/tenants/ \
  -H "Content-Type: application/json" \
  -d '{"name": "Acme", "namespace": "acme", "plan": "free"}'

# 2. Upload a document
curl -X POST http://127.0.0.1:8000/api/v1/documents/upload/<tenant_id> \
  -H "x-api-key: <api_key>" \
  -F "file=@machine_learning.txt"

# 3. Ask a question
curl -X POST http://127.0.0.1:8000/api/v1/query/<tenant_id> \
  -H "x-api-key: <api_key>" \
  -H "Content-Type: application/json" \
  -d '{"query": "What is machine learning?"}'
```

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/tenants/` | Create a tenant |
| GET | `/api/v1/tenants/` | List tenants (API keys hidden) |
| DELETE | `/api/v1/tenants/{tenant_id}` | Delete a tenant |
| POST | `/api/v1/documents/upload/{tenant_id}` | Upload a `.txt` or `.pdf` file |
| GET | `/api/v1/documents/{tenant_id}` | List documents |
| DELETE | `/api/v1/documents/{tenant_id}/{doc_id}` | Delete a document |
| POST | `/api/v1/query/{tenant_id}` | Ask a question (answer, sources, `has_relevant_data`) |
| GET | `/api/v1/metrics/{tenant_id}` | Usage metrics |

## 🧪 Evaluation

The eval set has 20 questions: 8 answerable from the sample documents and 12 that are out of scope and must return "no relevant information".

```bash
cp .env.example .env   # set RAG_BASE_URL, RAG_TENANT_ID, RAG_API_KEY
python eval_script.py
```

Upload the sample `.txt` files in this repo to a tenant first. Result: **20/20 correct, 100% retrieval hit rate** (internal eval set).
