# 5. Cấu hình Nâng cao

Phần này đặc biệt thiết kế cho các Kiến trúc sư phần mềm, lập trình viên muốn tuỳ biến cấp chuyên gia vào sâu lõi kiến trúc của System Agentic RAG.

## 5.1. Triển khai AI Model Chạy Cục bộ (Local Models/LLM)
Hệ thống cho phép ngắt kết nối Internet để suy luận mã hoá bảo mật nhờ tính năng gọi Local Model. Lợi ích ở đây là tránh rò rỉ Context Docs Data.
- Framework cung cấp Design Pattern bằng lớp `LLM_Factory` tại tệp tin chính `app/core/llm_factory.py`.
- Nếu bạn tích hợp bộ LLM local qua các backend chạy offline như `Ollama`, `vLLM` hay `Llama.cpp`, bạn có thể thêm logic phân nhánh bằng lệnh điều kiện `if provider == "local":` trong Factory và import hàm khởi tạo (Builder model) tương ứng của cộng đồng `langchain-community`. 
- Bằng Adapter Pattern, hệ thống Agent và RAG đứng ở vỏ bọc sẽ vẫn được liên kết uyển chuyển y nguyên.

## 5.2. Chuyển đổi Vector Database sang Cơ sở dữ liệu trường kì
Khởi nguyên dự án, RAG LlamaIndex hoạt động dựa vào "SimpleVectorStore" trong RAM. Nghĩa là tắt server dữ liệu Vector bị bay mất nhường lại bộ nhớ trống. Nếu scale lên Production, bạn chắc chắn muốn lưu Index vào ổ đĩa.
- Kiến trúc giải sẵn điểm rẽ (plugin point) tại `app/infrastructure/vectordb.py`.
- Nhắm thẳng tới hàm `get_vector_store()`, tráo đoạn mã return object cũ tới các object kết nối mới thông qua các lib như `QdrantVectorStore`, `MilvusVectorStore` hoặc `PgVector` được hỗ trợ mạnh mẽ bởi Llama Index. LlamaIndex sẽ xử trí phân mảnh ngầm từ DB mới mà không sứt mẻ gì cấu trúc Code Router.

## 5.3. Kịch bản System Prompt (Agent Persona Settings)
Agentic hoạt động xuất sắc là nhờ các kỹ sư "nhồi" thiết lập Prompt đầu tiên. Prompt quy định thái độ, cách phản ứng, các Format xuất JSON/Bảng của trợ lý AI.
- Vào thay đổi lõi File `app/services/agent_service.py`
- Tùy chỉnh trực tiếp trong khai báo chuỗi `system_message`. Hãy ghi chú các yêu cầu quy tắc xuất câu theo dạng Markdown. 
- **Ví dụ**: "Bạn là trợ lý cho phòng kế toán doanh nghiệp X", "Hãy từ chối bất kì câu hỏi nào đòi phân tích tin đồn không liên quan gì các file Index", hay "Luôn luôn trích dẫn nguồn văn bản lấy từ đâu". Agent (cơ chế Tool-Calling Loop) sẽ tự biết đường ngưng phân tích nếu chệch định hướng ngay.

## 5.4. Kích hoạt Server Sent Event / Stream Reply
Dự án có thể tạo sự hấp dẫn cho UI Frontend/App nếu AI hiện text giật từng dòng tương tự hiệu ứng của ChatGPT. 
- Mở Config LLM (thường ở llm_factory), truyền cờ `streaming=True` lúc sinh Model (vd OpenAILLM).
- Sửa Controller (`app/api/v1/chat.py`) từ `return JSONResponse` để tận dụng lớp `StreamingResponse` của bản thân FastAPI đính lồng Generator Function có Async Call Event vào nhằm bóc text truyền cho Frontend.
