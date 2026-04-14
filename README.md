# Agentic Rag Framework — README

## Overview

A production-grade AI backend built with **FastAPI**, **LangChain** (ReAct/Tool-Calling Agent), and **LlamaIndex** (RAG tool), following a Hybrid Adapter Pattern.

```
Client ──► FastAPI (MonitorMiddleware) ──► Auth (X-API-KEY) ──► /api/v1/chat
                                                                      │
                                                        LangChain Agent (LLM Factory)
                                                          │              │
                                                   Redis Memory   LlamaIndex RAG
                                                    (session)    (internal KB)
```

---

## Quick Start

### 1. Prerequisites

| Tool | Version |
|------|---------|
| Python | 3.10+ |
| Redis | 7.x |
| LLM API Key | — |

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env — fill in LLM_API_KEY, LLM_PROVIDER, and ALLOWED_API_KEYS at minimum
```

### 3. Add source documents (optional)

Place any `.pdf`, `.txt`, `.md`, or `.csv` files in the `data/` directory.  
These are loaded by LlamaIndex on startup and indexed into the knowledge base. Note that if you use Docker, this folder is bound to the container automatically.

### 4. Run the server

**Option A: Using Docker (Recommended for Production / Evaluation)**

This spins up the FastAPI app and a Redis container automatically.

```bash
docker-compose up -d --build
```
> View logs: `docker-compose logs -f api`

**Option B: Using Poetry (Local Development)**

Make sure you have Redis running locally on port `6379`.

```bash
# Install poetry if not available
pip install poetry

# Install dependencies
poetry install

# Run the server
poetry run uvicorn app.main:app --reload --port 8000
```

### 5. Access the Application

Visit [http://localhost:8000/docs](http://localhost:8000/docs) for the interactive Swagger UI.

---

## API Reference

### `POST /api/v1/chat`

> **Auth required** — `X-API-KEY` header

```json
// Request
{
  "session_id": "user-42-session-abc",
  "message": "What is our refund policy?"
}

// Response
{
  "session_id": "user-42-session-abc",
  "answer": "According to our internal knowledge base...",
  "trace_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6"
}
```

### `GET /api/v1/admin/health`

> Public — no auth required

```json
{ "status": "ok", "version": "0.1.0" }
```

### `POST /api/v1/admin/reindex`

> **Auth required** — triggers a full rebuild of the VectorStoreIndex

```json
// Request (optional source_dir override)
{ "source_dir": null }

// Response
{ "indexed_documents": 12, "message": "Successfully indexed 12 document(s)." }
```

---

## Architecture Layers

| Layer | File(s) | Technology |
|---|---|---|
| Auth | `app/core/security.py` | X-API-KEY header, stateless |
| Monitor | `app/middleware/monitor.py` | Loguru, trace_id, latency |
| RAG | `app/services/rag_service.py`, `app/tools/rag_tool.py` | LlamaIndex VectorStoreIndex |
| Memory | `app/services/memory_service.py` | Redis, RedisChatMessageHistory |
| Agent | `app/services/agent_service.py` | LangChain Tool-Calling Agent |

---

## Folder Structure

```
app/
├── api/v1/
│   ├── chat.py          # POST /api/v1/chat
│   └── admin.py         # GET/POST /api/v1/admin/*
├── core/
│   ├── config.py        # Pydantic settings
│   ├── llm_factory.py   # Multi-Model LLM Registry
│   └── security.py      # API-key auth dependency
├── middleware/
│   └── monitor.py       # Request observability middleware
├── services/
│   ├── agent_service.py # LangChain agent wiring
│   ├── memory_service.py# Redis memory factory
│   └── rag_service.py   # LlamaIndex index & query engine
├── tools/
│   └── rag_tool.py      # LlamaIndex → LangChain Tool adapter
├── infrastructure/
│   ├── logger.py        # Loguru configuration
│   ├── redis_client.py  # Redis connection wrapper
│   └── vectordb.py      # VectorDB plug-in point
├── schemas/
│   └── chat.py          # Pydantic request/response DTOs
└── main.py              # FastAPI app factory & entry point
data/                    # Raw source documents for RAG
```

---

## Extending to Production

- **Persistent VectorDB**: Replace the no-op `get_vector_store()` in `vectordb.py` with a Qdrant or Milvus integration.
- **Auth**: Rotate API keys without redeployment by changing the `ALLOWED_API_KEYS` env var.
- **Observability**: Replace `notify_error()` in `monitor.py` with a real Slack/PagerDuty webhook.
- **Streaming**: Set `streaming=True` on the OpenAI LLM and switch the endpoint to `StreamingResponse`.
