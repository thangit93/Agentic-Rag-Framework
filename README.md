# Agentic Rag Framework — README

## Overview

A production-grade AI backend built with **FastAPI**, **LangChain** (ReAct/Tool-Calling Agent), and **LlamaIndex** (RAG tool), following a Hybrid Adapter Pattern.

Supports **dual authentication**: legacy API-Key and **SSO/JWT** (Keycloak, Auth0, Azure AD, etc.) with **document-level access control**.

```
Client ──► FastAPI (MonitorMiddleware)
                │
                ├─ Auth: API Key (X-API-KEY) ─┐
                │                              ├─► AuthContext (user_id, roles, permissions)
                └─ Auth: SSO (Bearer JWT)  ───┘
                                                    │
                                          LangChain Agent (LLM Factory)
                                            │              │
                                     Redis Memory    LlamaIndex RAG
                                   (per-user session)  (metadata-filtered)
                                                              │
                                                      ┌───────┴───────┐
                                                      │   Database    │
                                                      │  (documents   │
                                                      │   + metadata) │
                                                      └───────────────┘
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
# Edit .env — fill in required values (see Environment Variables below)
```

### 3. Add source documents (optional)

Place any `.pdf`, `.txt`, `.md`, or `.csv` files in the `data/` directory.  
These are loaded by LlamaIndex on startup and indexed into the knowledge base.

Alternatively, use the **Document Upload API** (`POST /api/v1/admin/documents/upload`) to upload files with access-control metadata.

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

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `AUTH_MODE` | `api_key` | `api_key` (legacy) or `sso` (JWT-based) |
| `ALLOWED_API_KEYS` | — | Comma-separated API keys (when `AUTH_MODE=api_key`) |
| `SSO_JWKS_URL` | — | JWKS endpoint URL (when `AUTH_MODE=sso`) |
| `SSO_ISSUER` | — | Expected JWT `iss` claim |
| `SSO_AUDIENCE` | — | Expected JWT `aud` claim |
| `SSO_ALGORITHM` | `RS256` | JWT signing algorithm |
| `LLM_PROVIDER` | `openai` | `openai`, `anthropic`, or `google` |
| `LLM_MODEL` | `gpt-4o` | Model name |
| `LLM_API_KEY` | — | LLM API key |
| `EMBEDDING_PROVIDER` | `openai` | `openai` or `google` |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model name |
| `DATABASE_URL` | `sqlite+aiosqlite:///./agentic_rag.db` | Async DB URL |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection URL |
| `DATA_DIR` | `./data` | Raw source documents directory |

---

## API Reference

### `POST /api/v1/chat`

> **Auth required** — `X-API-KEY` header (api_key mode) or `Authorization: Bearer <JWT>` (sso mode)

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
  "trace_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "user_id": "user-42"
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

### `POST /api/v1/admin/documents/upload`

> **Auth required** — Upload a document with access-control metadata

Form data: `file`, `department`, `access_level`, `allowed_roles`, `description`

### `GET /api/v1/admin/documents`

> **Auth required** — List documents accessible to the current user

### `PATCH /api/v1/admin/documents/{doc_id}`

> **Auth required** — Update document metadata (owner or admin only)

### `DELETE /api/v1/admin/documents/{doc_id}`

> **Auth required** — Delete a document (owner or admin only)

---

## Architecture Layers

| Layer | File(s) | Technology |
|---|---|---|
| Auth | `app/core/security.py`, `app/core/auth_context.py` | Dual-mode: API-Key / SSO JWT (JWKS) |
| Monitor | `app/middleware/monitor.py` | Loguru, trace_id, latency |
| RAG | `app/services/rag_service.py`, `app/tools/rag_tool.py` | LlamaIndex VectorStoreIndex + metadata filters |
| Memory | `app/services/memory_service.py` | Redis, per-user namespaced history |
| Agent | `app/services/agent_service.py` | LangChain Tool-Calling Agent |
| Document Mgmt | `app/services/document_service.py`, `app/models/document.py` | SQLAlchemy async (SQLite / PostgreSQL) |
| LLM Factory | `app/core/llm_factory.py` | Multi-Model Registry (OpenAI, Anthropic, Google) |

---

## Folder Structure

```
app/
├── api/v1/
│   ├── chat.py              # POST /api/v1/chat
│   └── admin.py             # Admin endpoints (health, reindex, document CRUD)
├── core/
│   ├── config.py            # Pydantic settings (env vars)
│   ├── auth_context.py      # AuthContext dataclass (user identity)
│   ├── llm_factory.py       # Multi-Model LLM Registry
│   └── security.py          # Dual-mode auth (API-Key / SSO JWT)
├── middleware/
│   └── monitor.py           # Request observability middleware
├── models/
│   └── document.py          # SQLAlchemy ORM — documents table
├── services/
│   ├── agent_service.py     # LangChain agent wiring + AuthContext
│   ├── document_service.py  # Document CRUD + access control
│   ├── memory_service.py    # Redis memory (per-user namespaced)
│   └── rag_service.py       # LlamaIndex index + metadata filtering
├── tools/
│   └── rag_tool.py          # LlamaIndex → LangChain Tool adapter
├── infrastructure/
│   ├── database.py          # SQLAlchemy async engine + session
│   ├── logger.py            # Loguru configuration
│   ├── redis_client.py      # Redis connection wrapper
│   └── vectordb.py          # VectorDB plug-in point
├── schemas/
│   ├── chat.py              # Chat request/response DTOs
│   └── document.py          # Document management DTOs
└── main.py                  # FastAPI app factory & entry point
data/                        # Raw source documents for RAG
docs/
├── WIKI.md                  # Combined wiki
└── wiki/                    # Per-topic wiki pages
    ├── 01_Introduction.md
    ├── 02_Architecture.md
    ├── 03_Installation_and_Usage.md
    ├── 04_API_Reference.md
    ├── 05_Advanced_Configuration.md
    ├── 06_Authentication_SSO.md
    └── 07_Document_Management.md
```

---

## Extending to Production

- **Persistent VectorDB**: Replace the no-op `get_vector_store()` in `vectordb.py` with a Qdrant or Milvus integration.
- **Database**: Switch `DATABASE_URL` from SQLite to PostgreSQL for concurrent production workloads.
- **Auth**: Set `AUTH_MODE=sso` and configure your SSO provider's JWKS endpoint.
- **Observability**: Replace `notify_error()` in `monitor.py` with a real Slack/PagerDuty webhook.
- **Streaming**: Set `streaming=True` on the OpenAI LLM and switch the endpoint to `StreamingResponse`.
