# 🧠 Multi-Tenant RAG Platform (FastAPI + React)

A production-ready, multi-tenant Retrieval-Augmented Generation (RAG) platform built with FastAPI (backend) and React/Vite (frontend). Upload `.txt`/`.pdf` files, ask questions, get answers with cited source chunks, and strict tenant isolation — with a built-in "I don't know" guardrail to prevent hallucinations.

## 🚀 Live Demo

- 🔗 **Base URL:** [https://rag-platform-awm3.onrender.com](https://rag-platform-awm3.onrender.com)
- 🧪 **Swagger UI:** [https://rag-platform-awm3.onrender.com/docs](https://rag-platform-awm3.onrender.com/docs)
- 🖥️ **Live Frontend:** [https://rag-platform-frontend-three.vercel.app](https://rag-platform-frontend-three.vercel.app)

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
- ⏱️ **Rate Limiting:** Per-tenant hourly rate limit with automatic reset (`last_reset` timestamp).
- 🖥️ **React Frontend:** Upload + query UI with citations and guardrail indicator.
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
