#!/bin/bash
# Chuyển đến thư mục chứa dự án
cd /home/pi/FaceRecognitionForPi || exit

echo "Current directory: $(pwd)"
echo "Listing files:"
ls -la

# Kích hoạt virtual environment
echo "Activating virtual environment..."
source venv_new/bin/activate

# Kiểm tra xem python hiện tại là của virtual env không
echo "Using Python at: $(which python)"
python --version

# Chạy ứng dụng
python main.py
