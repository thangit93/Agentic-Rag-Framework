# 7. Quản lý Tài liệu & Phân quyền Truy cập

Framework sử dụng **relational database** (SQLite cho dev, PostgreSQL cho production) để lưu trữ thông tin file và metadata phân quyền, thay vì chỉ dựa vào thư mục `data/`.

## 7.1. Kiến trúc Document Management

```mermaid
graph TD
    Admin([Admin/Editor]) -->|Upload file + metadata| API[POST /admin/documents/upload]
    API --> Service[document_service.py]
    Service --> Disk[Lưu file vào disk<br/>data/uploads/]
    Service --> DB[(Database<br/>bảng documents)]
    
    User([User]) -->|Hỏi đáp| Chat[POST /api/v1/chat]
    Chat --> Agent[LangChain Agent]
    Agent --> RAG[RAG Service]
    RAG --> DocService[document_service<br/>get_accessible_documents]
    DocService --> DB
    RAG -->|Metadata Filters| VectorStore[(Vector Store)]
    VectorStore -.->|Filtered chunks| RAG
```

## 7.2. Bảng `documents` — Cấu trúc Database

| Column | Type | Mô tả |
|--------|------|--------|
| `id` | UUID | Khoá chính |
| `filename` | String | Tên gốc file upload |
| `file_path` | String | Đường dẫn lưu trữ trên disk |
| `file_hash` | String | SHA-256 — phát hiện trùng lặp |
| `file_size` | Integer | Kích thước file (bytes) |
| `owner_id` | String | `user_id` của người upload |
| `department` | String | Phòng ban sở hữu (`accounting`, `hr`...) |
| `access_level` | String | `public` / `internal` / `restricted` |
| `allowed_roles` | JSON | Danh sách roles được phép truy cập |
| `description` | Text | Mô tả tài liệu |
| `indexed_at` | DateTime | Thời điểm index vào vector store |
| `node_count` | Integer | Số nodes LlamaIndex tạo từ file |
| `created_at` | DateTime | Thời điểm tạo |
| `updated_at` | DateTime | Thời điểm cập nhật |

## 7.3. Quy tắc Phân quyền Truy cập

Một tài liệu được coi là **truy cập được** bởi user nếu thoả MỘT trong các điều kiện sau:

1. ✅ `access_level == "public"` — ai cũng thấy
2. ✅ `owner_id == user_id` — chính chủ sở hữu
3. ✅ Một trong các roles của user nằm trong `allowed_roles` của document
4. ✅ User có role `admin` — thấy tất cả

```mermaid
graph TD
    Q{User đang truy cập<br/>document X?}
    Q -->|access_level = public| YES[✅ Cho phép]
    Q -->|owner_id = user_id| YES
    Q -->|user.roles ∩ doc.allowed_roles ≠ ∅| YES
    Q -->|user.is_admin| YES
    Q -->|Không khớp điều kiện nào| NO[❌ Ẩn document]
```

## 7.4. API Endpoints Quản lý Tài liệu

### Upload — `POST /api/v1/admin/documents/upload`
Upload file kèm metadata phân quyền.

**Form Data:**
- `file` — File upload (multipart)
- `department` — Phòng ban (optional)
- `access_level` — `"public"` / `"internal"` / `"restricted"` (default: `"internal"`)
- `allowed_roles` — JSON array roles, ví dụ `'["analyst", "manager"]'`
- `description` — Mô tả (optional)

### Danh sách — `GET /api/v1/admin/documents`
Trả về danh sách tài liệu mà user hiện tại có quyền xem.

### Cập nhật — `PATCH /api/v1/admin/documents/{doc_id}`
Chỉ owner hoặc admin mới được cập nhật metadata.

**JSON Body:**
```json
{
  "department": "engineering",
  "access_level": "restricted",
  "allowed_roles": ["senior-engineer"]
}  
```

### Xoá — `DELETE /api/v1/admin/documents/{doc_id}`
Xoá file khỏi disk + xoá record trong DB. Chỉ owner hoặc admin.

## 7.5. Cấu hình Database

Trong file `.env`:
```env
# Dev (mặc định — zero config, không cần cài thêm gì)
DATABASE_URL=sqlite+aiosqlite:///./agentic_rag.db

# Production — PostgreSQL
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/agentic_rag
```

Database sẽ được tự động tạo bảng khi ứng dụng khởi động lần đầu (`init_db()` trong `main.py`).
