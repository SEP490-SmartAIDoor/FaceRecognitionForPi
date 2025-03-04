# door_controller.py
import time
import platform

IS_RASPBERRY_PI = platform.system() == "Linux" and platform.machine().startswith(("arm", "aarch"))

if IS_RASPBERRY_PI:
    try:
        import RPi.GPIO as GPIO
    except ImportError:
        print("[WARNING] RPi.GPIO module not found. Running in simulation mode.")
        IS_RASPBERRY_PI = False


class DoorController:
    def __init__(self, pin_a1a=14, pin_a2b=15):
        self.MOTOR_PIN_A1A = pin_a1a
        self.MOTOR_PIN_A2B = pin_a2b
        self.door_open = False
        self.last_open_time = 0

        # Only setup GPIO if we're on a Raspberry Pi
        if IS_RASPBERRY_PI:
            self.setup_gpio()
        else:
            print("[INFO] Running on Windows or non-Raspberry Pi system. GPIO control is simulated.")

    def setup_gpio(self):
        """Setup GPIO pins for motor control (only on Raspberry Pi)"""
        if IS_RASPBERRY_PI:
            # Thiết lập GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(self.MOTOR_PIN_A1A, GPIO.OUT)
            GPIO.setup(self.MOTOR_PIN_A2B, GPIO.OUT)

            # Đảm bảo motor tắt khi khởi động
            GPIO.output(self.MOTOR_PIN_A1A, GPIO.LOW)
            GPIO.output(self.MOTOR_PIN_A2B, GPIO.LOW)
            print(f"[INFO] GPIO pins set up: A1A={self.MOTOR_PIN_A1A}, A2B={self.MOTOR_PIN_A2B}")
        else:
            print("[INFO] GPIO setup simulated (non-Raspberry Pi system)")

    def open_door(self):
        """Mở cửa - quay motor theo chiều thuận hoặc giả lập trên hệ thống không phải Pi"""
        if IS_RASPBERRY_PI:
            GPIO.output(self.MOTOR_PIN_A1A, GPIO.HIGH)
            GPIO.output(self.MOTOR_PIN_A2B, GPIO.LOW)

        print("[INFO] Cửa mở")
        self.door_open = True
        self.last_open_time = time.time()

    def close_door(self):
        """Đóng cửa - quay motor theo chiều ngược hoặc giả lập trên hệ thống không phải Pi"""
        if IS_RASPBERRY_PI:
            GPIO.output(self.MOTOR_PIN_A1A, GPIO.LOW)
            GPIO.output(self.MOTOR_PIN_A2B, GPIO.HIGH)
            print("[INFO] Đang đóng cửa")
            time.sleep(0.1)  # Giữ motor chạy trong 0.1 giây
            GPIO.output(self.MOTOR_PIN_A1A, GPIO.LOW)
            GPIO.output(self.MOTOR_PIN_A2B, GPIO.LOW)
            print("[INFO] Cửa đóng")
        else:
            print("[INFO] Cửa đóng")

        self.door_open = False

    def is_door_open(self):
        """Trả về trạng thái hiện tại của cửa"""
        return self.door_open

    def get_last_open_time(self):
        """Trả về thời điểm mở cửa gần nhất"""
        return self.last_open_time

    def cleanup(self):
        """Giải phóng tài nguyên GPIO"""
        if self.door_open:
            self.close_door()

        if IS_RASPBERRY_PI:
            GPIO.cleanup()
            print("[INFO] GPIO resources cleaned up")
        else:
            print("[INFO] GPIO cleanup simulated (non-Raspberry Pi system)")