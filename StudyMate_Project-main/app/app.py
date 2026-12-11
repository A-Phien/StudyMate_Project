"""Chương trình khởi chạy tương thích; phần triển khai API nằm trong backend/main.py."""

import uvicorn


if __name__ == "__main__":
    # Giữ lệnh quen thuộc `python app.py` trong khi chạy API mới.
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=False)
