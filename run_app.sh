#!/bin/bash

# Di chuyển đến thư mục chứa script
cd "$(dirname "$0")"

# Kiểm tra và kích hoạt virtualenv
if [ -f "venv_new/bin/activate" ]; then
    source venv_new/bin/activate
else
    echo "[ERROR] Virtual environment not found at venv_new/"
    exit 1
fi

# In đường dẫn python đang dùng (debug)
echo "[INFO] Using Python: $(which python)"

# Chạy ứng dụng
./venv_new/bin/python main.py

