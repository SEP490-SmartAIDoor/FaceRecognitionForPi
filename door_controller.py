# door_controller.py
import time
import RPi.GPIO as GPIO


class DoorController:
    def __init__(self, pin_a1a=14, pin_a2b=15):
        self.MOTOR_PIN_A1A = pin_a1a
        self.MOTOR_PIN_A2B = pin_a2b
        self.door_open = False
        self.last_open_time = 0

        self.setup_gpio()

    def setup_gpio(self):
        # Thiết lập GPIO
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(self.MOTOR_PIN_A1A, GPIO.OUT)
        GPIO.setup(self.MOTOR_PIN_A2B, GPIO.OUT)

        # Đảm bảo motor tắt khi khởi động
        GPIO.output(self.MOTOR_PIN_A1A, GPIO.LOW)
        GPIO.output(self.MOTOR_PIN_A2B, GPIO.LOW)

    def open_door(self):
        """Mở cửa bằng cách quay motor theo chiều thuận"""
        GPIO.output(self.MOTOR_PIN_A1A, GPIO.HIGH)
        GPIO.output(self.MOTOR_PIN_A2B, GPIO.LOW)
        print("Đã mở cửa")
        self.door_open = True
        self.last_open_time = time.time()

    def close_door(self):
        """Đóng cửa bằng cách quay motor theo chiều ngược trong 0.1 giây"""
        GPIO.output(self.MOTOR_PIN_A1A, GPIO.LOW)
        GPIO.output(self.MOTOR_PIN_A2B, GPIO.HIGH)
        print("Đang đóng cửa")
        time.sleep(0.1)  # Giữ motor chạy trong 0.1 giây
        GPIO.output(self.MOTOR_PIN_A1A, GPIO.LOW)
        GPIO.output(self.MOTOR_PIN_A2B, GPIO.LOW)
        print("Đã đóng cửa hoàn tất")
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
        GPIO.cleanup()