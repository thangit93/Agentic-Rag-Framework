# 3. Hướng dẫn Cài đặt & Sử dụng

Kịch bản chạy chuẩn dành cho Framework này xoay quanh môi trường Python 3.10+ và Redis. Để đơn giản hóa, dự án cung cấp sẵn tệp cấu hình Docker.

## 3.1. Chuẩn bị biến môi trường
Các biến môi trường quyết định 60% hành vi của cấu trúc Agent và cơ chế bảo mật. Mở Terminal và nhân bản file mẫu `env.example`:

```bash
cp .env.example .env
```
Các tham số cực kỳ quan trọng cần điền:
- `LLM_PROVIDER`: Lựa chọn một trong các provider đang hỗ trợ (`openai`, `anthropic`, `local`). Thiết lập này thay đổi Factory Loader phía sau.
- `LLM_API_KEY`: Key dịch vụ API của AI Provider tương ứng.
- `ALLOWED_API_KEYS`: Key (có thể ngăn cách bởi dấu phẩy) mà Client/App phải gửi lên Backend nhằm vượt qua lớp Auth.

## 3.2. Cập nhật Dữ liệu Nội bộ (Data Ingestion)
- Để dự án có thể trả lời các kiến thức RAG chuyên sâu, hãy tải các tệp `.pdf`, `.md`, `.txt`, `.csv` vào thư mục `data/` ở thư mục gốc ngoài cùng.
- Nếu bạn đang dùng Docker, thư mục này được binding thẳng vào container. 
- Khi Application Container chạy lần đầu (Initial Startup), thành phần `LlamaIndex` sẽ quét (parse) toàn bộ các tệp tại thư mục này, xử lý cắt nhỏ thành Node và xây dựng thuật toán Vector Tree Indicies vào kho dữ liệu.

## 3.3. Khởi chạy 

### Chế độ Production / Server (Bằng Docker Compose)
Dùng cấu trúc Docker Compose để hệ thống tự gói cả FastAPI Backend server lẫn Redis Caching server vào cùng một Network nội bộ ảo.

```bash
# Build hệ thống container lần đầu hoặc có thay đổi requirements
docker-compose up -d --build
```
> Server sẽ tự động chạy song song tại cổng mạng `localhost:8000`.

### Chế độ phát triển Local (Poetry + Uvicorn)
Tiện hơn nếu bạn muốn edit code Python trực tiếp, áp dụng hot-reloading (vừa code dòng nào app thay đổi ngay dòng đấy). Đảm bảo máy tính Local của bạn đã tự chạy một daemon redis ở port `6379`.

```bash
# Cài tool package manager Poetry (nếu chưa cài)
pip install poetry

# Khởi tạo môi trường ảo và cài list phụ thuộc vào project
poetry install

# Chạy app FastAPI trên port 8000 của uvicorn theo module entrypoint
poetry run uvicorn app.main:app --reload --port 8000
```
