# 🧠 Multi-Tenant RAG Platform (FastAPI + React)

A production-ready, multi-tenant Retrieval-Augmented Generation (RAG) platform built with FastAPI (backend) and React/Vite (frontend). Upload PDFs/TXT files, ask questions, get answers with cited source chunks, and strict tenant isolation — with a built-in "I don't know" guardrail to prevent hallucinations.

## 🚀 Live Demo

🔗 **Base URL:** [https://rag-platform-awm3.onrender.com](https://rag-platform-awm3.onrender.com)  
🧪 **Interactive API Docs (Swagger UI):** [https://rag-platform-awm3.onrender.com/docs](https://rag-platform-awm3.onrender.com/docs)

*Note: Since this is hosted on Render's free tier, the instance might take 50-60 seconds to "wake up" on the first request.*

> ⚠️ **Render free tier note:** SQLite and ChromaDB use ephemeral storage on Render's free tier. Demo data (tenants, documents, embeddings) is temporary and resets on restart. For production, use a persistent disk or managed database.

## 🖥️ Frontend (React + Vite)

A simple React frontend is included in `frontend/`:

```bash
cd frontend
npm install
npm run dev