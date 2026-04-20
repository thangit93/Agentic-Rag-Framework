# 6. Hệ thống Xác thực — SSO & JWT Authentication

Framework hỗ trợ **hai chế độ xác thực** được điều khiển bởi biến môi trường `AUTH_MODE`:

## 6.1. Chế độ API Key (Legacy — Mặc định)
Dành cho phát triển local và test nhanh. Client gửi header `X-API-KEY` với giá trị nằm trong danh sách `ALLOWED_API_KEYS`.

```
AUTH_MODE=api_key
ALLOWED_API_KEYS=your-key-1,your-key-2
```

- Mọi request đều được coi là **anonymous** (`user_id = "anonymous"`).
- Không phân biệt quyền truy cập tài liệu — user thấy toàn bộ knowledge base.
- Phù hợp cho PoC, dev, và demo nhanh.

## 6.2. Chế độ SSO (JWT-based — Production)
Framework đóng vai trò **Resource Server** — nhận JWT token từ SSO Provider bên ngoài (Keycloak, Auth0, Azure AD, Google Workspace...), xác thực chữ ký qua JWKS, và extract thông tin user.

```
AUTH_MODE=sso
SSO_JWKS_URL=https://your-sso-provider.com/.well-known/jwks.json
SSO_ISSUER=https://your-sso-provider.com/
SSO_AUDIENCE=agentic-rag-api
SSO_ALGORITHM=RS256
```

Client gửi header `Authorization: Bearer <JWT_TOKEN>`.

### Luồng xác thực SSO

```mermaid
sequenceDiagram
    participant Client
    participant SSOProvider as SSO Provider<br/>(Keycloak/Auth0)
    participant Framework as Agentic RAG<br/>Framework

    Client->>SSOProvider: 1. Login (username/password)
    SSOProvider-->>Client: 2. JWT Token
    Client->>Framework: 3. POST /api/v1/chat<br/>Authorization: Bearer <JWT>
    Framework->>SSOProvider: 4. Fetch JWKS (cached 1h)
    Framework->>Framework: 5. Verify JWT signature + claims
    Framework->>Framework: 6. Extract AuthContext<br/>(user_id, roles, permissions)
    Framework-->>Client: 7. Response (filtered by user)
```

### AuthContext — "Hộ chiếu" của User
Sau khi verify JWT, hệ thống tạo một đối tượng `AuthContext` chứa:

| Field | Mô tả | Ví dụ |
|-------|--------|-------|
| `user_id` | ID duy nhất (JWT `sub` claim) | `"user-42"` |
| `email` | Email người dùng | `"thangtd@company.com"` |
| `roles` | Danh sách vai trò | `["admin", "analyst"]` |
| `permissions` | Quyền hạn chi tiết | `["docs:read", "docs:accounting"]` |

AuthContext được truyền xuyên suốt mọi layer (Agent → RAG → Memory) để phục vụ phân quyền tài liệu.

### Tương thích SSO Providers
Framework hỗ trợ nhiều cách cấu hình JWT claims:
- **Keycloak**: `realm_access.roles`
- **Auth0**: Custom claim `https://your-app.com/roles`
- **Azure AD**: `roles` claim trong token
- **Custom**: Bất kỳ JWT tiêu chuẩn nào với claims có cấu trúc

## 6.3. Role-Based Access Control
Các endpoint admin có thể yêu cầu role cụ thể:
- `POST /admin/documents/upload` — yêu cầu xác thực
- `DELETE /admin/documents/{id}` — chỉ owner hoặc admin
- `POST /admin/reindex` — yêu cầu xác thực

Trong chế độ `api_key`, role check được bỏ qua để đảm bảo backward compatibility.
