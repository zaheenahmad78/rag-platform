# 🧠 Multi-Tenant RAG Platform (FastAPI)

A production-ready, multi-tenant Retrieval-Augmented Generation (RAG) API built with FastAPI. Upload PDFs/TXT files, ask questions, get answers with cited source chunks, and strict tenant isolation — with a built-in "I don't know" guardrail to prevent hallucinations.

## 🚀 Live Demo

🔗 **Base URL:** [https://rag-platform-awm3.onrender.com](https://rag-platform-awm3.onrender.com)  
🧪 **Interactive API Docs (Swagger UI):** [https://rag-platform-awm3.onrender.com/docs](https://rag-platform-awm3.onrender.com/docs)

*Note: Since this is hosted on Render's free tier, the instance might take 50-60 seconds to "wake up" on the first request.*

## 🏗️ How It Works

1. **Create Tenant:** A new company gets a unique ID, namespace, and API Key.
2. **Upload Document:** The document is split into chunks (500 chars, 100 overlap), converted into embeddings (`all-MiniLM-L6-v2`), and stored in ChromaDB under that tenant's isolated collection.
3. **Query:** When a question is asked, the system searches *only* within that tenant's collection, applies a **hybrid guardrail** (cosine similarity ≥ 0.25 **AND** keyword overlap > 0), and generates an answer using the retrieved context.
4. **Citations:** Every answer includes `source_chunks` with filename, snippet, and similarity score.
5. **"I don't know":** If no relevant context is found (below threshold or no keyword match), the system returns `"No relevant information found in the documents."` with `has_relevant_data: false`.

## ✨ Key Features

- 🔐 **Tenant Isolation:** Data from one tenant is completely invisible to others (strict API key & per-tenant Chroma collection).
- 📄 **Document Ingestion:** Upload and index `.txt` / `.pdf` files for specific tenants.
- 🤖 **RAG Querying:** Real embeddings (`all-MiniLM-L6-v2`) + ChromaDB cosine similarity + LLM integration (OpenAI optional, with extractive fallback).
- 📎 **Source Citations:** Every answer returns the retrieved chunks with scores for transparency.
- 🚫 **Hallucination Guardrail:** Hybrid similarity + keyword-overlap check prevents answering out-of-scope questions.
- 🗂️ **CRUD Operations:** Create, read, and delete tenants and their documents via a clean API.
- 💾 **Persistence:** SQLite for tenant/document metadata + ChromaDB persistent storage. Data survives server restarts.
- ⚡ **FastAPI Performance:** Built with async support.

## 🛠️ Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Language** | Python 3.11+ |
| **Web Framework** | FastAPI |
| **Vector Database** | ChromaDB (cosine similarity) |
| **Embedding Model** | `all-MiniLM-L6-v2` (Sentence Transformers) |
| **LLM Integration** | OpenAI GPT-3.5/4 (optional) + extractive fallback |
| **Data Storage** | SQLite |
| **Deployment** | Docker / Render |

## 📋 Prerequisites

- Python 3.11+
- Git
- Docker (optional)
- OpenAI API Key (optional — system works without it via extractive fallback)

## 🔧 Installation & Setup

### 1. Clone the Repository
```bash
git clone https://github.com/zaheenahmad78/rag-platform.git
cd rag-platform
