# door_controller.py
import time
import threading


# Tạo lớp mô phỏng GPIO
class DummyGPIO:
    BCM = 0
    OUT = 0
    HIGH = 1
    LOW = 0

    @staticmethod
    def setmode(*args, **kwargs):
        pass

    @staticmethod
    def setup(*args, **kwargs):
        pass

    @staticmethod
    def output(*args, **kwargs):
        pass

    @staticmethod
    def cleanup(*args, **kwargs):
        pass


# Cố gắng import GPIO thực, nếu không được thì dùng phiên bản mô phỏng
try:
    import RPi.GPIO as GPIO

    print("[INFO] Using real GPIO")
except Exception as e:
    print(f"[WARNING] Could not import GPIO, using dummy implementation: {e}")
    GPIO = DummyGPIO()


class DoorController:
    def __init__(self, pin_a1a, pin_a2b):
        self.pin_a1a = pin_a1a
        self.pin_a2b = pin_a2b
        self.door_open = False
        self.last_open_time = 0
        self.lock = threading.Lock()

        try:
            # Cài đặt GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(self.pin_a1a, GPIO.OUT)
            GPIO.setup(self.pin_a2b, GPIO.OUT)
            # Đặt trạng thái ban đầu - cửa đóng
            GPIO.output(self.pin_a1a, GPIO.LOW)
            GPIO.output(self.pin_a2b, GPIO.LOW)
            print("[INFO] Door controller initialized")
        except Exception as e:
            print(f"[WARNING] Door controller working in simulation mode: {e}")

    def open_door(self):
        with self.lock:
            try:
                # Mô phỏng mở cửa
                print("[INFO] Opening door...")
                GPIO.output(self.pin_a1a, GPIO.HIGH)
                GPIO.output(self.pin_a2b, GPIO.LOW)
                self.door_open = True
                self.last_open_time = time.time()
            except Exception as e:
                print(f"[WARNING] Simulated door opening: {e}")
                self.door_open = True
                self.last_open_time = time.time()

    def close_door(self):
        with self.lock:
            try:
                # Mô phỏng đóng cửa
                print("[INFO] Closing door...")
                GPIO.output(self.pin_a1a, GPIO.LOW)
                GPIO.output(self.pin_a2b, GPIO.LOW)
                self.door_open = False
            except Exception as e:
                print(f"[WARNING] Simulated door closing: {e}")
                self.door_open = False

    def is_door_open(self):
        return self.door_open

    def get_last_open_time(self):
        return self.last_open_time

    def cleanup(self):
        try:
            GPIO.cleanup()
        except Exception as e:
            print(f"[WARNING] Simulated GPIO cleanup: {e}")