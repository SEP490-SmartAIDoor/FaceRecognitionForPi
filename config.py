# config.py
# Cấu hình hệ thống

# Đường dẫn đến file model đã train
MODEL_PATH = "08dd4f05-be0e-4728-8211-6556cee1af82_model.pkl"

# Danh sách ID được phép mở cửa
AUTHORIZED_IDS = ["0fc203fa-d40b-47b7-8e7f-68ab67ec798d", "d6a583e1-4e2e-4e4f-8970-6ac697737346"]

# Cấu hình chân GPIO
MOTOR_PIN_A1A = 14
MOTOR_PIN_A2B = 15

# Cấu hình camera
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480

# Cấu hình nhận diện
RECOGNITION_THRESHOLD = 0.7  # Ngưỡng tin cậy khi nhận diện
MAX_STABLE_FRAMES = 3        # Số frame liên tiếp để xác nhận nhận diện ổn định
MIN_OPEN_INTERVAL = 10       # Thời gian tối thiểu giữa các lần mở cửa (giây)
DOOR_OPEN_DURATION = 5       # Thời gian giữ cửa mở (giây)