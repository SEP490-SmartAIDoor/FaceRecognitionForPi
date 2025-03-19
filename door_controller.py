# door_controller.py - Updated for Raspberry Pi OS Bookworm
import time
import threading
import os
import sys

# Kiểm tra nếu chạy trong môi trường giả lập
# Đặt giá trị này thành True để chỉ sử dụng giả lập, kể cả trên Raspberry Pi
SIMULATION_MODE = os.environ.get('DOOR_SIMULATION', 'false').lower() == 'true'


# Tạo lớp mô phỏng GPIO
class DummyGPIO:
    BCM = 0
    OUT = 0
    HIGH = 1
    LOW = 0

    @staticmethod
    def setmode(*args, **kwargs):
        print("[SIM] GPIO setmode called")

    @staticmethod
    def setup(*args, **kwargs):
        print(f"[SIM] GPIO setup called: {args}, {kwargs}")

    @staticmethod
    def output(pin, value):
        state = "HIGH" if value == DummyGPIO.HIGH else "LOW"
        print(f"[SIM] GPIO output: pin {pin} set to {state}")

    @staticmethod
    def cleanup(*args, **kwargs):
        print("[SIM] GPIO cleanup called")


# Cố gắng import lgpio hoặc gpiod (thư viện mới cho Bookworm) trước,
# sau đó thử RPi.GPIO nếu thất bại
if not SIMULATION_MODE:
    try:
        # Thử sử dụng lgpio trước (thư viện mới và tốt hơn cho Raspberry Pi Bookworm)
        import lgpio as GPIO

        GPIO_MODE = "LGPIO"
        print("[INFO] Using lgpio library")


        # Tạo một lớp bọc để lgpio có giao diện giống với RPi.GPIO
        class LGPIOWrapper:
            BCM = 0
            OUT = 1
            HIGH = 1
            LOW = 0

            def __init__(self):
                self.chip = lgpio.gpiochip_open(0)  # Mở gpiochip0
                self.initialized_pins = set()

            def setmode(self, mode):
                # lgpio không sử dụng setmode, không làm gì
                pass

            def setup(self, pin, mode):
                if pin not in self.initialized_pins:
                    lgpio.gpio_claim_output(self.chip, pin)
                    self.initialized_pins.add(pin)

            def output(self, pin, value):
                lgpio.gpio_write(self.chip, pin, value)

            def cleanup(self):
                for pin in self.initialized_pins:
                    try:
                        lgpio.gpio_free(self.chip, pin)
                    except:
                        pass
                lgpio.gpiochip_close(self.chip)


        GPIO = LGPIOWrapper()

    except ImportError:
        try:
            # Thử sử dụng gpiod (thay thế thứ hai cho Bookworm)
            import gpiod

            GPIO_MODE = "GPIOD"
            print("[INFO] Using gpiod library")


            # Tạo một lớp bọc để gpiod có giao diện giống với RPi.GPIO
            class GPIODWrapper:
                BCM = 0
                OUT = 1
                HIGH = 1
                LOW = 0

                def __init__(self):
                    self.chip = gpiod.Chip('gpiochip0')
                    self.lines = {}

                def setmode(self, mode):
                    # gpiod không sử dụng setmode, không làm gì
                    pass

                def setup(self, pin, mode):
                    if pin not in self.lines:
                        config = gpiod.LineRequest()
                        config.consumer = "door_controller"
                        config.request_type = gpiod.LineRequest.DIRECTION_OUTPUT
                        self.lines[pin] = self.chip.get_line(pin)
                        self.lines[pin].request(config)

                def output(self, pin, value):
                    if pin in self.lines:
                        self.lines[pin].set_value(value)

                def cleanup(self):
                    for line in self.lines.values():
                        line.release()
                    self.chip.close()


            GPIO = GPIODWrapper()

        except ImportError:
            try:
                # Cuối cùng thử RPi.GPIO (cũ)
                import RPi.GPIO as GPIO

                GPIO_MODE = "RPI_GPIO"
                print("[INFO] Using RPi.GPIO library")
            except ImportError as e:
                print(f"[WARNING] Could not import any GPIO library, using dummy implementation: {e}")
                GPIO = DummyGPIO()
                GPIO_MODE = "DUMMY"
                SIMULATION_MODE = True
            except Exception as e:
                print(f"[WARNING] Unexpected error importing GPIO: {e}")
                GPIO = DummyGPIO()
                GPIO_MODE = "DUMMY"
                SIMULATION_MODE = True
    except Exception as e:
        print(f"[WARNING] Unexpected error with GPIO libraries: {e}")
        GPIO = DummyGPIO()
        GPIO_MODE = "DUMMY"
        SIMULATION_MODE = True
else:
    print("[INFO] Running in simulation mode (forced by environment)")
    GPIO = DummyGPIO()
    GPIO_MODE = "DUMMY"


class DoorController:
    def __init__(self, pin_a1a, pin_a2b):
        self.pin_a1a = pin_a1a
        self.pin_a2b = pin_a2b
        self.door_open = False
        self.last_open_time = 0
        self.lock = threading.Lock()
        self.simulation_mode = SIMULATION_MODE
        self.gpio_mode = GPIO_MODE

        if not self.simulation_mode:
            try:
                # Cài đặt GPIO
                if self.gpio_mode == "RPI_GPIO":
                    GPIO.setmode(GPIO.BCM)
                GPIO.setup(self.pin_a1a, GPIO.OUT)
                GPIO.setup(self.pin_a2b, GPIO.OUT)
                # Đặt trạng thái ban đầu - cửa đóng
                GPIO.output(self.pin_a1a, GPIO.LOW)
                GPIO.output(self.pin_a2b, GPIO.LOW)
                print(f"[INFO] Door controller initialized with {self.gpio_mode}")
            except Exception as e:
                print(f"[WARNING] Error initializing GPIO, switching to simulation mode: {e}")
                self.simulation_mode = True
        else:
            print("[INFO] Door controller initialized in simulation mode")

    def open_door(self):
        with self.lock:
            # Record the state change regardless of GPIO success
            self.door_open = True
            self.last_open_time = time.time()

            if not self.simulation_mode:
                try:
                    # Mở cửa bằng GPIO
                    print("[INFO] Opening door using GPIO...")
                    GPIO.output(self.pin_a1a, GPIO.HIGH)
                    GPIO.output(self.pin_a2b, GPIO.LOW)
                except Exception as e:
                    print(f"[WARNING] Error controlling GPIO when opening door: {e}")
                    # Switch to simulation if GPIO fails
                    self.simulation_mode = True
            else:
                # Mô phỏng mở cửa trong chế độ giả lập
                print("[SIM] Opening door (simulated)...")

    def close_door(self):
        with self.lock:
            # Record the state change regardless of GPIO success
            self.door_open = False

            if not self.simulation_mode:
                try:
                    # Đóng cửa bằng GPIO
                    print("[INFO] Closing door using GPIO...")
                    GPIO.output(self.pin_a1a, GPIO.LOW)
                    GPIO.output(self.pin_a2b, GPIO.LOW)
                except Exception as e:
                    print(f"[WARNING] Error controlling GPIO when closing door: {e}")
                    # Switch to simulation if GPIO fails
                    self.simulation_mode = True
            else:
                # Mô phỏng đóng cửa trong chế độ giả lập
                print("[SIM] Closing door (simulated)...")

    def is_door_open(self):
        return self.door_open

    def get_last_open_time(self):
        return self.last_open_time

    def cleanup(self):
        if not self.simulation_mode:
            try:
                GPIO.cleanup()
                print("[INFO] GPIO resources cleaned up")
            except Exception as e:
                print(f"[WARNING] Error cleaning up GPIO: {e}")
        else:
            print("[SIM] GPIO cleanup (simulated)")


# Ví dụ cách sử dụng:
if __name__ == "__main__":
    try:
        # Sử dụng pin 14 và 15 cho điều khiển cửa
        door = DoorController(14, 15)

        print("Mở cửa...")
        door.open_door()
        time.sleep(2)

        print("Đóng cửa...")
        door.close_door()

    except KeyboardInterrupt:
        print("Chương trình bị dừng bởi người dùng")
    finally:
        if 'door' in locals():
            door.cleanup()
        print("Chương trình kết thúc")