# 4. Tài liệu Phân giải Đặc tả API

Các API được phát triển đâm chồi từ module cốt lõi FastAPI qua đó tự động tạo trang Swagger UI tiêu chuẩn. Bạn có thể xem ngay và kiểm thử (Run Tests) trên trình duyệt bằng cách truy cập **`http://localhost:8000/docs`**.

Dưới đây diễn giải quy cách và tư duy ứng dụng của các nhóm HTTP endpoints:

## 4.1. Core: Trò chuyện (Chat Completion)
Tác nhân lõi tương tác với User theo định dạng State-aware.

- **Endpoint:** `POST /api/v1/chat`
- **Chức năng:** Nhận hội thoại mới, truyền thẳng cho hệ thống Agent xử lý theo bộ nhớ hội thoại đã cache.
- **Bảo Mật (Auth):** Bắt buộc chèn Headers `X-API-KEY: <tuỳ_mã_nằm_trong_file_.env>`
**Body Form (Request JSON):**
```json
{
  "session_id": "us01239-session-abcxyz",
  "message": "Nhiệm vụ và chi phí đăng ký giấy kinh doanh hiện nay tốn bao nhiêu thời gian và tiền?"
}
```
**Body Trả về (Response JSON):**
```json
{
  "session_id": "us01239-session-abcxyz",
  "answer": "Dựa vào bộ hồ sơ biểu mẫu mới nhất tại điều 42, mức phí là...",
  "trace_id": "99f826d4-d3c2-11ef-a1b2-req-trace"
}
```

## 4.2. Khôi phục/Cập nhật CSDL nội bộ
- **Endpoint:** `POST /api/v1/admin/reindex`
- **Chức năng:** Hữu ích mỗi khi bạn thả thêm file Pdf mới vào ổ đĩa trên máy chủ (thư mục `data/`) mà kiên quyết không muốn tắt/khởi động lại process Backend. Gọi API này sẽ ép LlamaIndex dọn trống bộ chỉ mục Ram cũ, index lại các file vào DB.
- **Bảo Mật (Auth):** Tương tự API Chat (Bảo vệ thông qua X-API-KEY).
**Body:**
```json
{ "source_dir": null }
```

## 4.3. Theo dõi System Status (Health Check)
- **Endpoint:** `GET /api/v1/admin/health`
- **Chức năng:** Luồng ping server siêu nhẹ cho Loadbalancer / hoặc định tuyến Ingress k8s / docker swarm (Liveness probe). 
- **Quyền hạn:** Không yêu cầu API Key.
```json
{
  "status": "ok", 
  "version": "0.1.0"
}
```
