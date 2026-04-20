# 📚 Agentic RAG Framework Wiki

Chào mừng đến với bộ Wiki của **Agentic RAG Framework**! Tài liệu này cung cấp cái nhìn toàn diện về kiến trúc, cách hoạt động, và hướng dẫn sử dụng/tùy biến ứng dụng.

---

## 📑 Mục lục
1. [Giới thiệu Chung](#1-giới-thiệu-chung)
2. [Kiến trúc Hệ thống](#2-kiến-trúc-hệ-thống-hybrid-adapter-pattern)
3. [Cấu trúc Thư mục và Các Lớp (Layers)](#3-cấu-trúc-thư-mục-và-các-lớp)
4. [Hướng dẫn Cài đặt & Triển khai](#4-hướng-dẫn-cài-đặt--triển-khai)
5. [API Reference](#5-api-reference)
6. [Quản trị Cơ sở dữ liệu (RAG Customization)](#6-quản-trị-cơ-sở-dữ-liệu--rag)
7. [Khả năng Mở rộng & Đa Mô hình (Multi-Model)](#7-khả-năng-mở-rộng--multi-model)

---

## 1. Giới thiệu Chung
**Agentic RAG Framework** là một  backend AI cấp sản xuất (production-grade), được xây dựng trên ngôn ngữ Python với **FastAPI**. 
Framework giải quyết bài toán truy vấn dữ liệu từ bộ tri thức cá nhân/doanh nghiệp thông qua cơ chế RAG (Retrieval-Augmented Generation), đồng thời kết hợp Agent để có thể lập luận linh hoạt thông thái hơn.

**Đặc điểm nổi bật:**
- Tối ưu hóa phản hồi với tư duy tự quyết (Agentic) của **LangChain**.
- Khả năng xử lý chunking/indexing chuyên sâu bằng **LlamaIndex**.
- Có sẵn hệ thống theo dõi hiệu suất (Observability), bộ đệm (Memory) bằng Redis.
- Thiết kế module hóa dễ dàng mở rộng sang Multi-Model (OpenAI, Anthropic, Local) và đổi cấu trúc VectorDB.

---

## 2. Kiến trúc Hệ thống (Hybrid Adapter Pattern)
Framework kết hợp sức mạnh của 2 thư viện AI phổ biến nhất: **LangChain** và **LlamaIndex**.
Sự kết hợp này tuân theo mẫu thiết kế **Adapter Pattern**:

*   **LangChain (Bộ não - Tác nhân):** Chịu trách nhiệm quản lý phiên hội thoại, ghi nhớ, lên kế hoạch (ReAct) và dẫn hướng công cụ (Tool Routing).
*   **LlamaIndex (Công cụ chuyên môn - Retriever):** Chuyên trách làm RAG Engine. Khi LangChain Agent nhận thấy cần kiểm tra tài liệu nội bộ, nó sẽ gọi LlamaIndex thông qua một "RAG Tool".

**Luồng phản hồi (Flow Diagram):**
```mermaid
graph TD
    User([Người dùng]) -->|POST /api/v1/chat| FastAPI
    FastAPI -->|Middleware: Monitor & Auth| API_Router
    API_Router --> Agent[LangChain Agent / LLM Factory]
    Agent <-->|Truy xuất / Lưu trữ Lịch sử| Redis[(Redis Memory)]
    Agent -->|Gọi công cụ (khi cần)| RAGTool[RAG Tool Adapter]
    RAGTool -->|Truy vấn| QueryEngine[LlamaIndex Query Engine]
    QueryEngine <-->|Vector & Similarity Search| VectorDB[(Vector DB)]
    QueryEngine -.-> RAGTool
    RAGTool -.-> Agent
    Agent -.-> FastAPI
    FastAPI -.-> User
```

---

## 3. Cấu trúc Thư mục và Các Lớp
Hệ thống tuân thủ thiết kế phân lớp rõ ràng nhằm tối đa khả năng bảo trì.

### Cấu trúc cơ bản
```text
AgenticRagFramework/
├── app/
│   ├── api/          # Nơi định nghĩa các Endpoints (FastAPI)
│   ├── core/         # Biến môi trường, Factory, Security (Auth)
│   ├── middleware/   # Theo dõi Log, Catch Error (Loguru)
│   ├── services/     # Trái tim của hệ thống: Logic Agent, RAG, Memory
│   ├── tools/        # Adapter chuyển đổi Query Engine thành LangChain Tool
│   ├── infrastructure/# Cấu trúc hạ tầng ngoài (Redis, Qdrant/Milvus, Logger)
│   ├── schemas/      # Định nghĩa chuẩn Req/Res bằng Pydantic
│   └── main.py       # Tệp gắn kết FastAPI (entry-point)
├── data/             # Nơi chứa nội dung tri thức (.pdf, .txt, .md, .csv)
├── pyproject.toml    # Quản lý dependency (Poetry)
└── docker-compose.yml# Docker
```

### Chi tiết các lớp
| Layer / Tên | File(s) Đảm Nhiệm | Công nghệ cốt lõi | Vai trò |
| :--- | :--- | :--- | :--- |
| **Auth** | `app/core/security.py` | API Keys Verification | Đảm bảo an ninh RESTful (X-API-KEY header). |
| **Monitor** | `app/middleware/monitor.py` | Loguru | Theo dõi thời gian (latency), trace ID, lưu vết từng request. |
| **Memory** | `app/services/memory_service.py` | Redis | Lưu trữ mạch hội thoại ngắn hạn (short-term) cho từng session. |
| **RAG** | `app/services/rag_service.py`, `app/tools/rag_tool.py` | LlamaIndex | Đánh chỉ mục, tìm kiếm và bóc tách thông tin thô. |
| **Agent** | `app/services/agent_service.py` | LangChain | Tác nhân quyết định, điều phối LLM và gọi RAG khi cần. |

---

## 4. Hướng dẫn Cài đặt & Triển khai

### 4.1. Điều kiện tiên quyết:
- **Python:** Phiên bản ≥ 3.10
- **Redis:** Phiên bản 7.x
- **Khóa API của LLM** (OpenAI, Anthropic, v.v...)

### 4.2. Khởi tạo cấu hình (Environment Setup)
Tại thư mục gốc dự án:
```bash
cp .env.example .env
```
Mở tệp `.env` và tùy chỉnh các giá trị như:
- `LLM_API_KEY`: API Key (ví dụ của OpenAI)
- `LLM_PROVIDER`: Chọn nhà cung cấp (`openai`, `anthropic`, `local`,...)
- `ALLOWED_API_KEYS`: Key để Client gửi tới Server lấy phân quyền hệ thống.

### 4.3. Nạp tài liệu vào (Ingestion)
Chuẩn bị các tài liệu nội bộ (.pdf, .csv, .md, .txt) và thả thẳng vào thư mục `data/`. Hệ thống (LlamaIndex) sẽ tự động quét và thu thập vào Base Vector Index trong lần chạy đầu tiên.

### 4.4. Khởi chạy 
**Cách 1: Sử dụng Docker (Khuyến nghị cho Sản xuất)**
Hệ thống sẽ chạy ngầm cả API Server và Redis Server.
```bash
docker-compose up -d --build
```
> Kiểm tra Logs: `docker-compose logs -f api`

**Cách 2: Chạy độc lập Local (Poetry)**
Yêu cầu đã cài sẵn `Redis` chạy port `6379`.
```bash
poetry install
poetry run uvicorn app.main:app --reload --port 8000
```

Truy cập API Docs tại: **[http://localhost:8000/docs](http://localhost:8000/docs)** để xem tương tác Swagger UI.

---

## 5. API Reference

Dưới đây là đặc tả các route giao tiếp chính được Public ra:

### 5.1. Chat Endpoint `POST /api/v1/chat`
Nơi người dùng hỏi đáp theo Session.
- **Yêu cầu bảo mật:** Header `X-API-KEY` bắt buộc.
- **Body JSON:**
    ```json
    {
      "session_id": "user-42-session-abc",
      "message": "Chi phí duy trì sản phẩm này là bao nhiêu?"
    }
    ```
- **Response JSON:**
    ```json
    {
      "session_id": "user-42-session-abc",
      "answer": "Dựa trên tài liệu công ty, chi phí duy trì sản phẩm là...",
      "trace_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6"
    }
    ```

### 5.2. System Health `GET /api/v1/admin/health`
Kiểm tra tình trạng sống của API.
- **Yêu cầu bảo mật:** Không (Public).
- **Trạng thái trả về:** `{"status": "ok", "version": "0.1.0"}`

### 5.3. Re-index Knowledge `POST /api/v1/admin/reindex`
Bắt buộc VectorDB nạp lại dữ liệu thư mục `/data` (Dùng khi tài liệu cập nhật mới).
- **Yêu cầu bảo mật:** Header `X-API-KEY`.
- **Body JSON (Có thể empty):** `{"source_dir": null }`
- **Response JSON:** `{"indexed_documents": 12, "message": "Successfully indexed 12 document(s)."}`

---

## 6. Khả năng Mở rộng & Multi-Model
Framework hướng tới quy mô enterprise, do đó việc thay máu các module được thiết kế mở.

### Chỉnh sửa hoặc Mở rộng LLM
Thư mục `app/core/llm_factory.py` có khả năng cắm (plug) nhiều nhà cung cấp khác nhau hoặc Local Modal. Bạn có thể thay đổi `LLM_PROVIDER` trong `.env` và code factory sẽ gọi LangChain models tương ứng.

### Persisting VectorDB
Hệ thống hiện tại tích hợp bộ trỏ Vector cơ bản. Tuy nhiên tại thư mục `infrastructure/vectordb.py`, bạn có thể sửa code của hàm `get_vector_store()` để cắm **Qdrant**, **Milvus** hoặc **ChromaDB** phục vụ cho dữ liệu hàng triệu Docs và tìm kiếm lưu trữ trường kỳ (Persistent), thay đổi này không ảnh hưởng đến Router hay Logic Agent.

### Streaming
Để kích hoạt tính năng đánh chữ tạch tạch theo thời gian thực (Streaming) giống ChatGPT. Bạn cần set `streaming=True` bên trong bộ LLM initialization (ví dụ OpenAI) và thay đổi Endpoint Controller qua dùng kiểu `StreamingResponse` của FastAPI.

---
*Văn bản Wiki này được tạo từ hệ thống thiết kế Agentic RAG Framework. Nếu cần chỉnh sửa bất kỳ module nào, vui lòng theo sát kiến trúc Hybrid LlamaIndex-LangChain.*
