# Sử dụng Python 3.10 slim cho dung lượng nhẹ
FROM python:3.10-slim

# Ngăn Python tạo file .pyc và bật unbuffered stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    POETRY_VERSION=1.8.2 \
    POETRY_VIRTUALENVS_CREATE=false \
    POETRY_NO_INTERACTION=1

# Thiết lập thư mục làm việc
WORKDIR /app

# Cài đặt curl và build-essential
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl build-essential \
    && rm -rf /var/lib/apt/lists/*

# Cài đặt Poetry
RUN pip install "poetry==$POETRY_VERSION"

# Copy các file cấu hình dependency trước để cache layer này
COPY pyproject.toml poetry.lock* ./

# Cài đặt thư viện production (bỏ qua dev)
RUN poetry install --without dev --no-root

# Copy toàn bộ source code vào container
COPY . .

# Expose port FastAPI
EXPOSE 8000

# Chạy server Uvicorn
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
