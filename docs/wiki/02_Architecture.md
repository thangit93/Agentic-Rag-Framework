# 2. Kiến trúc Hệ thống

Framework này sử dụng mô hình **Hybrid Adapter Pattern** độc đáo bằng cách kết hợp hai "ông lớn" trong thế giới AI: **LangChain** và **LlamaIndex**.

## 2.1. Tại sao lại kết hợp LangChain và LlamaIndex?
- **LangChain (Bộ não điều phối):** LangChain cực kỳ xuất sắc trong việc xây dựng các Agent có khả năng sử dụng công cụ (Tool-calling), theo dõi bộ nhớ hội thoại (Memory), và định hình logic ReAct (Lý luận và Hành động).
- **LlamaIndex (Chuyên gia truy xuất):** LlamaIndex là siêu sao trong lĩnh vực RAG (Retrieval-Augmented Generation). Nó cung cấp các thuật toán cắt nhỏ tài liệu (chunking), đánh chỉ mục (indexing), và truy xuất theo độ tương đồng (similarity search) cực kỳ tối ưu.

**Giải pháp:** LangChain đóng vai trò làm hệ thống lõi. LlamaIndex được bọc lại trong một "Tool Adapter" và cung cấp cho LangChain sử dụng.

## 2.2. Sơ đồ luồng xử lý
```mermaid
graph TD
    A[Người dùng] -->|POST Yêu cầu /api/v1/chat| B(FastAPI Router)
    B --> C{LangChain Agent}
    C <-->|Tham chiếu Hội thoại| D[(Redis Memory)]
    C -->|Quyết định Cần dữ liệu| E[RAG Tool Adapter]
    E --> F[LlamaIndex Query Engine]
    F <-->|Tìm kiếm Vector| G[(Vector DB)]
    F -.->|Văn bản thô| E
    E -.->|Insight| C
    C -.->|Câu trả lời tổng hợp| B
    B -.-> A
```

## 2.3. Chi tiết các Layer trong Project
Các lớp trong `app/` được phân tách chặt chẽ theo tư tưởng Clean Architecture:

- **`api/` (Presentation Layer):** Chứa các routers. Lớp này không xử lý business logic, chỉ nhận Requests, phân giải cấu trúc (validate thông qua Pydantic schemas) và điều hướng.
- **`core/` (Core Config & Settings):** 
  - `config.py`: Khởi tạo và nạp toàn bộ cấu hình hệ thống từ biến môi trường nội bộ.
  - `security.py`: Bảo mật (Authentication stateless qua API Hook kiểm tra X-API-KEY).
  - `llm_factory.py`: Định nghĩa Factory Pattern giúp đẻ ra object LLM Model thích hợp trong tiến trình runtime.
- **`middleware/`:** Chắn giữa Server và API router. Nổi bật là `monitor.py` giúp ghi chú (Loguru) mọi request đi qua, sinh ra ID dấu vết theo dõi vòng đời của luồng hành động (trace request), đo đạc tính năng server latency.
- **`services/` (Business Logic Tập trung):**
  - `agent_service.py`: Gói gọn cấu hình bộ não LangChain Agent, đưa danh sách Tool vào.
  - `rag_service.py`: Nơi thiết lập Document loaders, Chunking mechanism, VectorStoreIndex Query Engine của LlamaIndex làm lõi lõi.
  - `memory_service.py`: Trì hoãn và bảo lưu Short-term contexts hội thoại bằng công nghệ In-memory db của Redis.
- **`tools/`:** Điểm phân làn (Adapter Layer cốt lõi), ví dụ file `rag_tool.py` che đấu Query Engine của LlamaIndex sâu dưới mảng `BaseTool` – ngôn ngữ duy nhất LangChain có thể gọi điện tự động.
- **`infrastructure/`:** Lưu code trỏ Driver xuống cơ chế bên ngoài (VD: Driver kết nối Redis, setup Logging chuẩn).
