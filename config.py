# config.py
"""
Configuration settings for the face recognition door system
"""

# Đường dẫn đến file model đã train
MODEL_PATH = "08dd4f05-be0e-4728-8211-6556cee1af82_model.pkl"

# Danh sách ID được phép mở cửa
AUTHORIZED_IDS = ["0fc203fa-d40b-47b7-8e7f-68ab67ec798d", "d6a583e1-4e2e-4e4f-8970-6ac697737346"]

# Cấu hình chân GPIO
MOTOR_PIN_A1A = 14
MOTOR_PIN_A2B = 15

# Door operation settings
DOOR_OPEN_DURATION = 5.0  # Time to keep door open (seconds)
MIN_OPEN_INTERVAL = 2.0   # Minimum time between door open operations

# Cấu hình camera
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480
MAX_STABLE_FRAMES = 10

# Cấu hình nhận diện
RECOGNITION_THRESHOLD = 0.7  # Ngưỡng tin cậy khi nhận diện
SHOW_WINDOW = True

# API Configuration
API_BASE_URL = " https://8402-118-69-70-166.ngrok-free.app"  # Base URL for the backend API
API_TIMEOUT = 10  # API request timeout in seconds
ENABLE_API_VERIFICATION = True  # Whether to verify employee access with the API
LOG_ACCESS_TO_API = True  # Whether to log access events to the API