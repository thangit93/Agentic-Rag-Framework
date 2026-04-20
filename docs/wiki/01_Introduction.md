# 1. Giới thiệu Agentic RAG Framework

Agentic RAG Framework là một hệ thống backend AI cấp sản phẩm, mạnh mẽ, được thiết kế để giải quyết bài toán truy vấn và suy luận dựa trên tập dữ liệu cục bộ/doanh nghiệp.

## Mục tiêu của Framework
- **Tuỳ biến cao:** Cho phép dễ dàng chuyển đổi giữa các nhà cung cấp LLM, từ đám mây (OpenAI, Anthropic) đến các mô hình chạy nội bộ (Local Models).
- **Hạn chế Ảo giác (Hallucinations):** Sử dụng RAG để ép LLM trả lời dựa vào các tài liệu đã được cung cấp thay vì tự bịa kiến thức.
- **Tư duy thông thái (Agentic):** Không giống như các pipeline RAG tuyến tính đơn thuần, Framework này triển khai một *"Agent"* (tác nhân). Agent có khả năng tự đánh giá câu hỏi của người dùng, xác định xem công cụ/dữ liệu nào là cần thiết, gọi tool và trả về kết luận cuối cùng.
- **Sẵn sàng triển khai:** Tích hợp bảo mật (API keys), theo dõi log (observability), và bộ nhớ hội thoại tự động với Redis.

## Đối tượng sử dụng
Các kỹ sư AI, hệ thống phần mềm doanh nghiệp cần một bộ khung nền tảng để triển khai chatbot tài liệu, trợ lý ảo hoặc hệ thống AI nội bộ bảo mật mà không muốn bắt đầu mọi thứ từ đầu.
