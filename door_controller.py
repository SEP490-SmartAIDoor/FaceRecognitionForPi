# # door_controller.py
# import time
# import threading
# import os
# import sys
#
# # Kiểm tra nếu chạy trong môi trường giả lập
# # Đặt giá trị này thành True để chỉ sử dụng giả lập, kể cả trên Raspberry Pi
# SIMULATION_MODE = os.environ.get('DOOR_SIMULATION', 'false').lower() == 'true'
#
#
# # Tạo lớp mô phỏng GPIO
# class DummyGPIO:
#     BCM = 0
#     OUT = 0
#     HIGH = 1
#     LOW = 0
#
#     @staticmethod
#     def setmode(*args, **kwargs):
#         print("[SIM] GPIO setmode called")
#
#     @staticmethod
#     def setup(*args, **kwargs):
#         print(f"[SIM] GPIO setup called: {args}, {kwargs}")
#
#     @staticmethod
#     def output(pin, value):
#         state = "HIGH" if value == DummyGPIO.HIGH else "LOW"
#         print(f"[SIM] GPIO output: pin {pin} set to {state}")
#
#     @staticmethod
#     def cleanup(*args, **kwargs):
#         print("[SIM] GPIO cleanup called")
#
#
# # Cố gắng import GPIO thực chỉ nếu không ở chế độ giả lập
# if not SIMULATION_MODE:
#     try:
#         import RPi.GPIO as GPIO
#
#         print("[INFO] Using real GPIO")
#     except ImportError as e:
#         print(f"[WARNING] Could not import GPIO, using dummy implementation: {e}")
#         GPIO = DummyGPIO()
#         SIMULATION_MODE = True
#     except Exception as e:
#         print(f"[WARNING] Unexpected error importing GPIO: {e}")
#         GPIO = DummyGPIO()
#         SIMULATION_MODE = True
# else:
#     print("[INFO] Running in simulation mode (forced by environment)")
#     GPIO = DummyGPIO()
#
#
# class DoorController:
#     def __init__(self, pin_a1a, pin_a2b):
#         self.pin_a1a = pin_a1a
#         self.pin_a2b = pin_a2b
#         self.door_open = False
#         self.last_open_time = 0
#         self.lock = threading.Lock()
#         self.simulation_mode = SIMULATION_MODE
#
#         if not self.simulation_mode:
#             try:
#                 # Cài đặt GPIO
#                 GPIO.setmode(GPIO.BCM)
#                 GPIO.setup(self.pin_a1a, GPIO.OUT)
#                 GPIO.setup(self.pin_a2b, GPIO.OUT)
#                 # Đặt trạng thái ban đầu - cửa đóng
#                 GPIO.output(self.pin_a1a, GPIO.LOW)
#                 GPIO.output(self.pin_a2b, GPIO.LOW)
#                 print("[INFO] Door controller initialized with real GPIO")
#             except Exception as e:
#                 print(f"[WARNING] Error initializing GPIO, switching to simulation mode: {e}")
#                 self.simulation_mode = True
#         else:
#             print("[INFO] Door controller initialized in simulation mode")
#
#     def open_door(self):
#         with self.lock:
#             # Record the state change regardless of GPIO success
#             self.door_open = True
#             self.last_open_time = time.time()
#
#             if not self.simulation_mode:
#                 try:
#                     # Mở cửa bằng GPIO
#                     print("[INFO] Opening door using GPIO...")
#                     GPIO.output(self.pin_a1a, GPIO.HIGH)
#                     GPIO.output(self.pin_a2b, GPIO.LOW)
#                 except Exception as e:
#                     print(f"[WARNING] Error controlling GPIO when opening door: {e}")
#                     # Switch to simulation if GPIO fails
#                     self.simulation_mode = True
#             else:
#                 # Mô phỏng mở cửa trong chế độ giả lập
#                 print("[SIM] Opening door (simulated)...")
#
#     def close_door(self):
#         with self.lock:
#             # Record the state change regardless of GPIO success
#             self.door_open = False
#
#             if not self.simulation_mode:
#                 try:
#                     # Đóng cửa bằng GPIO
#                     print("[INFO] Closing door using GPIO...")
#                     GPIO.output(self.pin_a1a, GPIO.LOW)
#                     GPIO.output(self.pin_a2b, GPIO.LOW)
#                 except Exception as e:
#                     print(f"[WARNING] Error controlling GPIO when closing door: {e}")
#                     # Switch to simulation if GPIO fails
#                     self.simulation_mode = True
#             else:
#                 # Mô phỏng đóng cửa trong chế độ giả lập
#                 print("[SIM] Closing door (simulated)...")
#
#     def is_door_open(self):
#         return self.door_open
#
#     def get_last_open_time(self):
#         return self.last_open_time
#
#     def cleanup(self):
#         if not self.simulation_mode:
#             try:
#                 GPIO.cleanup()
#                 print("[INFO] GPIO resources cleaned up")
#             except Exception as e:
#                 print(f"[WARNING] Error cleaning up GPIO: {e}")
#         else:
#             print("[SIM] GPIO cleanup (simulated)")

# door_controller.py - Phiên bản đơn giản chỉ dùng mô phỏng
import time
import threading

class DoorController:
    def __init__(self, pin_a1a=None, pin_a2b=None):
        self.door_open = False
        self.last_open_time = 0
        self.lock = threading.Lock()
        print("[INFO] Door controller initialized in simulation mode only")

    def open_door(self):
        with self.lock:
            print("[SIM] Opening door (simulated)...")
            self.door_open = True
            self.last_open_time = time.time()

    def close_door(self):
        with self.lock:
            print("[SIM] Closing door (simulated)...")
            self.door_open = False

    def is_door_open(self):
        return self.door_open

    def get_last_open_time(self):
        return self.last_open_time

    def cleanup(self):
        print("[SIM] Resources cleaned up (simulated)")