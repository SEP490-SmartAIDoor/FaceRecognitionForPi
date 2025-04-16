#!/bin/bash

# Di chuyển đến thư mục chứa script
cd "$(dirname "$0")"

# kích hoạt virtualenv
source new_venv/bin/activate

# Chạy ứng dụng
python main.py

