# config.py
"""
Configuration settings for the face recognition door system
"""
# KHÔNG ĐƯỢC PHÉP THAY ĐỔI TRONG ĐÂY KHI KHÔNG CÓ SỰ ĐỒNG Ý CỦA NGƯỜI QUẢN TRỊ HỆ THỐNG

########################################## Cấu hình thiết bị nhận diện ###########################################
COMPANY_ID = "08dd7bd6-1a49-4f4d-8c76-780f0bcafdec"  # ID của công ty triển khai thiết bị này
DEVICE_NAME = "Door-Main-Entrance"  # Tên của thiết bị này, có thể để trống
GATE_ID = "08dd7bf5-4156-4f57-8761-e2cae6a607b3"  # ID của cửa/gate trong hệ thống








###################################################################################################################





################################################ Cấu hình hệ thống ###############################################
# Cấu hình backend
API_BASE_URL = "https://4ad8-42-115-92-223.ngrok-free.app"  # Base URL for the backend API
API_TIMEOUT = 10  # API request timeout in seconds
ENABLE_API_VERIFICATION = True  # Whether to verify employee access with the API
LOG_ACCESS_TO_API = True  # Whether to log access events to the API

# Cấu hình SignalR
SIGNALR_HUB_URL = "https://4ad8-42-115-92-223.ngrok-free.app"  # URL của ModelUpdateHub
ENABLE_MODEL_AUTO_UPDATE = True  # Tự động cập nhật model khi có model mới được triển khai

# Đường dẫn đến file model đã train
MODEL_PATH = "08dd4f05-be0e-4728-8211-6556cee1af82_model.pkl"
MODELS_DIRECTORY = "models"  # Thư mục lưu trữ các file model

# RabbitMQ configuration
RABBITMQ_HOSTNAME = "localhost"
RABBITMQ_PORT = 5672
RABBITMQ_USERNAME = "admin"
RABBITMQ_PASSWORD = "admin123"

# Cấu hình chân GPIO
MOTOR_PIN_A1A = 14
MOTOR_PIN_A2B = 15
OPEN_DOOR_BUTTON_PIN = 17

# Door operation settings
DOOR_OPEN_DURATION = 8.0  # Time to keep door open (seconds)
MIN_OPEN_INTERVAL = 1.0   # Minimum time between door open operations
MOTOR_RUN_TIME = 2.0      # Time to run the motor to open/close the door

# Cấu hình camera
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480
MAX_STABLE_FRAMES = 5

# Cấu hình nhận diện
RECOGNITION_THRESHOLD = 0.7  # Ngưỡng tin cậy khi nhận diện
SHOW_WINDOW = True

# Hiển thị cả cửa vào và cửa ra
DUAL_CAMERA_MODE = False  # Bật chế độ 2 camera (vào/ra)
################################################################################################################