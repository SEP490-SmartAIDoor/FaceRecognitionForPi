# Hệ thống Mở cửa Nhận diện Khuôn mặt

Dự án này là một hệ thống mở cửa tự động sử dụng nhận diện khuôn mặt với AI trên Raspberry Pi 4.

## Cấu trúc dự án

Dự án được tổ chức thành các module riêng biệt để dễ bảo trì:

- `face_recognizer.py`: Module xử lý nhận diện khuôn mặt sử dụng FaceNet
- `door_controller.py`: Module điều khiển động cơ mở cửa
- `ui_helper.py`: Module tạo giao diện người dùng trên video stream
- `config.py`: File cấu hình tập trung
- `main.py`: Chương trình chính kết hợp các module

## Yêu cầu phần cứng

- Raspberry Pi 4 Model B (64-bit) hoặc Raspberry Pi 5
- Camera (Pi Camera hoặc USB camera)
- Mạch điều khiển motor (kết nối với chân GPIO 14 và 15)
- Màn hình hiển thị (tùy chọn)

## Cài đặt

1. Cài đặt Raspberry Pi OS 64-bit mới nhất
2. Cài đặt Python 3.11:

```bash
sudo apt update
sudo apt install -y build-essential libssl-dev zlib1g-dev \
libbz2-dev libreadline-dev libsqlite3-dev wget curl llvm \
libncurses5-dev libncursesw5-dev xz-utils tk-dev libffi-dev \
liblzma-dev libgdbm-dev libgdbm-compat-dev libnss3-dev

cd /tmp
wget https://www.python.org/ftp/python/3.11.8/Python-3.11.8.tgz
tar -xf Python-3.11.8.tgz
cd Python-3.11.8

./configure --enable-optimizations --prefix=/usr/local
make -j $(nproc)
sudo make altinstall
```

3. Cài đặt các thư viện cần thiết:

```bash
pip3.11 install -r requirements.txt
```

## Cấu hình

Chỉnh sửa file `config.py` để tùy chỉnh các thông số:

- `MODEL_PATH`: Đường dẫn đến file model nhúng khuôn mặt (.pkl)
- `AUTHORIZED_IDS`: Danh sách ID được phép mở cửa
- `MOTOR_PIN_A1A`, `MOTOR_PIN_A2B`: Chân GPIO điều khiển motor
- Các thông số khác: kích thước camera, ngưỡng nhận diện, v.v.

## Chạy ứng dụng

```bash
python3.11 main.py
```

## Sử dụng

1. Hệ thống sẽ hiển thị video stream với khung nhận diện ở giữa
2. Đặt khuôn mặt vào khung để nhận diện
3. Nếu nhận diện thành công và ID được ủy quyền, cửa sẽ tự động mở
4. Cửa sẽ tự động đóng sau khoảng thời gian cấu hình
5. Nhấn phím 'q' để thoát chương trình

## Bảo trì

Mỗi module có thể được bảo trì riêng biệt:

- Để thay đổi thuật toán nhận diện: chỉnh sửa `face_recognizer.py`
- Để thay đổi cơ chế điều khiển cửa: chỉnh sửa `door_controller.py`
- Để thay đổi giao diện: chỉnh sửa `ui_helper.py`
- Để thay đổi cấu hình: chỉnh sửa `config.py`

## Tạo file model nhúng khuôn mặt

Nếu bạn cần tạo file `face_embeddings.pkl` từ đầu:

```python
# Mã ví dụ để tạo file embeddings
import pickle
from facenet_pytorch import InceptionResnetV1
import torch
import cv2
from PIL import Image
import torchvision.transforms as transforms

# Khởi tạo model
model = InceptionResnetV1(pretrained='vggface2').eval()

# Tạo transforms
transform = transforms.Compose([
    transforms.Resize((160, 160)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5])
])

# Tạo embeddings từ ảnh và lưu vào file
employee_db = {
    "Anh": {"embedding": your_embedding_1, "count": 1},
    "Quang": {"embedding": your_embedding_2, "count": 1},
    "Tai": {"embedding": your_embedding_3, "count": 1}
}

with open("face_embeddings.pkl", "wb") as f:
    pickle.dump(employee_db, f)
```
