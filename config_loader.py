import os
import sys
import json
import config as system_config  # Cấu hình cố định

# Dùng thư mục làm việc hiện tại thay vì vị trí của executable
BASE_DIR = os.getcwd()
# Nếu file config.json nằm trong thư mục con "config" của dự án:
CONFIG_JSON_PATH = os.path.join(BASE_DIR, 'config', 'config.json')

# Mặc định nếu không có file json
user_config = {
    "COMPANY_ID": None,
    "DEVICE_NAME": None,
    "GATE_ID": None
}

if os.path.exists(CONFIG_JSON_PATH):
    try:
        with open(CONFIG_JSON_PATH, 'r') as f:
            json_data = json.load(f)
            user_config.update(json_data)
    except Exception as e:
        print(f"[WARNING] Could not load config.json: {e}")
else:
    print(f"[WARNING] config.json not found at: {CONFIG_JSON_PATH}")

class Config:
    # --- Cấu hình có thể chỉnh được (user JSON) ---
    COMPANY_ID = user_config.get("COMPANY_ID")
    DEVICE_NAME = user_config.get("DEVICE_NAME")
    GATE_ID = user_config.get("GATE_ID")
    MODEL_PATH = user_config.get("MODEL_PATH")

    # --- Cấu hình hệ thống cố định (from config.py) ---
    API_BASE_URL = getattr(system_config, "API_BASE_URL", None)
    API_TIMEOUT = getattr(system_config, "API_TIMEOUT", 10)
    ENABLE_API_VERIFICATION = getattr(system_config, "ENABLE_API_VERIFICATION", True)
    LOG_ACCESS_TO_API = getattr(system_config, "LOG_ACCESS_TO_API", True)

    SIGNALR_HUB_URL = getattr(system_config, "SIGNALR_HUB_URL", None)
    ENABLE_MODEL_AUTO_UPDATE = getattr(system_config, "ENABLE_MODEL_AUTO_UPDATE", False)

    MODELS_DIRECTORY = getattr(system_config, "MODELS_DIRECTORY", "./models")

    RABBITMQ_HOSTNAME = getattr(system_config, "RABBITMQ_HOSTNAME", "localhost")
    RABBITMQ_PORT = getattr(system_config, "RABBITMQ_PORT", 5672)
    RABBITMQ_USERNAME = getattr(system_config, "RABBITMQ_USERNAME", "guest")
    RABBITMQ_PASSWORD = getattr(system_config, "RABBITMQ_PASSWORD", "guest")

    MOTOR_PIN_A1A = getattr(system_config, "MOTOR_PIN_A1A", 17)
    MOTOR_PIN_A2B = getattr(system_config, "MOTOR_PIN_A2B", 18)
    OPEN_DOOR_BUTTON_PIN = getattr(system_config, "OPEN_DOOR_BUTTON_PIN", 27)

    DOOR_OPEN_DURATION = getattr(system_config, "DOOR_OPEN_DURATION", 5)
    MIN_OPEN_INTERVAL = getattr(system_config, "MIN_OPEN_INTERVAL", 10)
    MOTOR_RUN_TIME = getattr(system_config, "MOTOR_RUN_TIME", 2)

    CAMERA_WIDTH = getattr(system_config, "CAMERA_WIDTH", 640)
    CAMERA_HEIGHT = getattr(system_config, "CAMERA_HEIGHT", 480)
    MAX_STABLE_FRAMES = getattr(system_config, "MAX_STABLE_FRAMES", 5)

    RECOGNITION_THRESHOLD = getattr(system_config, "RECOGNITION_THRESHOLD", 0.8)
    SHOW_WINDOW = getattr(system_config, "SHOW_WINDOW", False)
    DUAL_CAMERA_MODE = getattr(system_config, "DUAL_CAMERA_MODE", False)

def update_model_path(new_model_path):
    """
    Cập nhật MODEL_PATH trong file config.json và cập nhật biến user_config.
    """
    global user_config
    user_config["MODEL_PATH"] = new_model_path
    try:
        with open(CONFIG_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(user_config, f, ensure_ascii=False, indent=4)
        print(f"[INFO] Updated config.json with new MODEL_PATH: {new_model_path}")
    except Exception as e:
        print(f"[ERROR] Failed to update config.json: {e}")
