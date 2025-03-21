# door_controller.py - Updated for Precise Motor Control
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
        import lgpio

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
                self.motor_timer = None

            def setmode(self, mode):
                # lgpio không sử dụng setmode, không làm gì
                pass

            def setup(self, pin, mode):
                if pin not in self.initialized_pins:
                    lgpio.gpio_claim_output(self.chip, pin)
                    self.initialized_pins.add(pin)

            def output(self, pin, value):
                lgpio.gpio_write(self.chip, pin, value)

            def motor_stop_timer(self, a1a_pin, a2b_pin):
                """Dừng motor sau một khoảng thời gian"""
                self.output(a1a_pin, self.LOW)
                self.output(a2b_pin, self.LOW)

            def controlled_motor_output(self, a1a_pin, a2b_pin, duration=None):
                """
                Điều khiển motor với khả năng dừng sau một khoảng thời gian
                """
                # Hủy bỏ timer cũ nếu tồn tại
                if self.motor_timer:
                    self.motor_timer.cancel()

                # Đảm bảo dừng motor trước khi điều khiển
                self.output(a1a_pin, self.LOW)
                self.output(a2b_pin, self.LOW)
                time.sleep(0.1)  # Nhỏ delay để đảm bảo motor dừng hẳn

                # Điều khiển motor mở cửa
                self.output(a1a_pin, self.HIGH)
                self.output(a2b_pin, self.LOW)

                # Nếu có duration, tạo timer để dừng motor
                if duration is not None:
                    self.motor_timer = threading.Timer(duration, self.motor_stop_timer, args=(a1a_pin, a2b_pin))
                    self.motor_timer.start()

            def cleanup(self):
                # Hủy timer nếu còn tồn tại
                if self.motor_timer:
                    self.motor_timer.cancel()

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
                    self.motor_timer = None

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

                def motor_stop_timer(self, a1a_pin, a2b_pin):
                    """Dừng motor sau một khoảng thời gian"""
                    self.output(a1a_pin, self.LOW)
                    self.output(a2b_pin, self.LOW)

                def controlled_motor_output(self, a1a_pin, a2b_pin, duration=None):
                    """
                    Điều khiển motor với khả năng dừng sau một khoảng thời gian
                    """
                    # Đảm bảo dừng motor trước khi điều khiển
                    self.output(a1a_pin, self.LOW)
                    self.output(a2b_pin, self.LOW)
                    time.sleep(0.1)  # Nhỏ delay để đảm bảo motor dừng hẳn

                    # Điều khiển motor mở cửa
                    self.output(a1a_pin, self.HIGH)
                    self.output(a2b_pin, self.LOW)

                    # Nếu có duration, tạo timer để dừng motor
                    if duration is not None:
                        self.motor_timer = threading.Timer(duration, self.motor_stop_timer, args=(a1a_pin, a2b_pin))
                        self.motor_timer.start()

                def cleanup(self):
                    # Hủy timer nếu còn tồn tại
                    if self.motor_timer:
                        self.motor_timer.cancel()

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
    def __init__(self, pin_a1a, pin_a2b, open_duration=10.0, motor_run_time=0.5):
        self.pin_a1a = pin_a1a
        self.pin_a2b = pin_a2b
        self.door_open = False
        self.last_open_time = 0
        self.lock = threading.Lock()
        self.simulation_mode = SIMULATION_MODE
        self.gpio_mode = GPIO_MODE
        self.open_duration = open_duration  # Thời gian giữ cửa ở trạng thái mở (để nhân viên đi qua)
        self.motor_run_time = motor_run_time  # Thời gian động cơ chạy để mở/đóng cửa

        # Các biến theo dõi trạng thái
        self.auto_close_timer = None  # Timer để đóng cửa sau khoảng thời gian
        self.motor_timer = None  # Timer để dừng động cơ sau khi chạy đủ thời gian
        self.in_transition = False  # Cửa đang trong quá trình mở hoặc đóng
        self.closing_door = False  # Đánh dấu cửa đang trong quá trình đóng

        if not self.simulation_mode:
            try:
                # Cài đặt GPIO
                if self.gpio_mode == "RPI_GPIO":
                    GPIO.setmode(GPIO.BCM)
                GPIO.setup(self.pin_a1a, GPIO.OUT)
                GPIO.setup(self.pin_a2b, GPIO.OUT)

                # Đặt trạng thái ban đầu - cửa đóng, motor dừng
                GPIO.output(self.pin_a1a, GPIO.LOW)
                GPIO.output(self.pin_a2b, GPIO.LOW)

                print(f"[INFO] Door controller initialized with {self.gpio_mode}")
            except Exception as e:
                print(f"[WARNING] Error initializing GPIO, switching to simulation mode: {e}")
                self.simulation_mode = True
        else:
            print("[INFO] Door controller initialized in simulation mode")

    def _stop_motor(self):
        """Dừng động cơ bằng cách tắt cả hai đầu ra"""
        if not self.simulation_mode:
            try:
                GPIO.output(self.pin_a1a, GPIO.LOW)
                GPIO.output(self.pin_a2b, GPIO.LOW)
                print("[INFO] Motor stopped")
            except Exception as e:
                print(f"[WARNING] Error stopping motor: {e}")
        else:
            print("[SIM] Motor stopped (simulated)")

        # Cửa không còn trong trạng thái chuyển tiếp khi motor dừng
        self.in_transition = False

        # Nếu đang trong quá trình đóng cửa và motor đã dừng, đánh dấu cửa đã đóng
        if self.closing_door:
            self.door_open = False  # Đã đóng xong
            self.closing_door = False  # Không còn đang đóng
            print("[INFO] Door is now fully closed")

    def _run_motor_open(self):
        """Chạy động cơ để mở cửa trong một khoảng thời gian ngắn"""
        if self.in_transition:
            print("[WARNING] Door is already in transition, ignoring open command")
            return

        self.in_transition = True
        self.closing_door = False

        if not self.simulation_mode:
            try:
                # Đảm bảo dừng động cơ trước
                self._stop_motor()
                time.sleep(0.1)  # Delay nhỏ để đảm bảo động cơ đã dừng

                # Chạy động cơ theo chiều mở cửa
                print(f"[INFO] Running motor to open door for {self.motor_run_time} seconds...")
                GPIO.output(self.pin_a1a, GPIO.HIGH)
                GPIO.output(self.pin_a2b, GPIO.LOW)

                # Hủy timer cũ nếu tồn tại
                if self.motor_timer:
                    self.motor_timer.cancel()

                # Tạo timer mới để dừng động cơ sau thời gian mở
                self.motor_timer = threading.Timer(self.motor_run_time, self._stop_motor)
                self.motor_timer.start()
            except Exception as e:
                print(f"[WARNING] Error running motor to open door: {e}")
                self.in_transition = False
                if not self.simulation_mode:
                    self._stop_motor()  # Đảm bảo động cơ dừng trong trường hợp lỗi
        else:
            print(f"[SIM] Running motor to open door for {self.motor_run_time} seconds (simulated)...")
            # Mô phỏng timer dừng trong chế độ mô phỏng
            if self.motor_timer:
                self.motor_timer.cancel()
            self.motor_timer = threading.Timer(self.motor_run_time, self._stop_motor)
            self.motor_timer.start()

    def _run_motor_close(self):
        """Chạy động cơ để đóng cửa trong một khoảng thời gian ngắn"""
        if self.in_transition:
            print("[WARNING] Door is already in transition, ignoring close command")
            return

        self.in_transition = True
        self.closing_door = True

        if not self.simulation_mode:
            try:
                # Đảm bảo dừng động cơ trước
                self._stop_motor()
                time.sleep(0.1)  # Delay nhỏ để đảm bảo động cơ đã dừng

                # Chạy động cơ theo chiều đóng cửa
                print(f"[INFO] Running motor to close door for {self.motor_run_time} seconds...")
                GPIO.output(self.pin_a1a, GPIO.LOW)
                GPIO.output(self.pin_a2b, GPIO.HIGH)  # Đảo chiều quay

                # Hủy timer cũ nếu tồn tại
                if self.motor_timer:
                    self.motor_timer.cancel()

                # Tạo timer mới để dừng động cơ sau thời gian đóng
                self.motor_timer = threading.Timer(self.motor_run_time, self._stop_motor)
                self.motor_timer.start()
            except Exception as e:
                print(f"[WARNING] Error running motor to close door: {e}")
                self.in_transition = False
                self.closing_door = False
                if not self.simulation_mode:
                    self._stop_motor()  # Đảm bảo động cơ dừng trong trường hợp lỗi
        else:
            print(f"[SIM] Running motor to close door for {self.motor_run_time} seconds (simulated)...")
            # Mô phỏng timer dừng trong chế độ mô phỏng
            if self.motor_timer:
                self.motor_timer.cancel()
            self.motor_timer = threading.Timer(self.motor_run_time, self._stop_motor)
            self.motor_timer.start()

    def open_door(self, duration=None):
        """
        Mở cửa với chức năng đóng tự động

        Quá trình:
        1. Kiểm tra nếu cửa đã mở hoặc đang trong quá trình chuyển tiếp thì không làm gì thêm
        2. Động cơ chạy để mở cửa (self.motor_run_time giây)
        3. Động cơ dừng, cửa ở trạng thái mở
        4. Chờ (self.open_duration hoặc duration giây)
        5. Tự động đóng cửa sau thời gian chờ

        :param duration: Thời gian giữ cửa mở (giây). Nếu None, sử dụng giá trị mặc định
        """
        with self.lock:
            # Nếu cửa đã mở hoặc đang trong quá trình đóng/mở, không thực hiện thêm hành động nào
            if self.door_open:
                print(f"[DEBUG] Door already open, not activating motor again")
                return

            # Nếu cửa đang trong quá trình đóng, không cho phép mở lại ngay lập tức
            if self.closing_door or self.in_transition:
                print(f"[DEBUG] Door is in transition (closing: {self.closing_door}), cannot open now")
                return

            # Hủy timer đóng cửa cũ nếu tồn tại
            if self.auto_close_timer:
                self.auto_close_timer.cancel()

            # Đặt trạng thái và thời gian
            self.door_open = True
            self.last_open_time = time.time()

            # Chạy động cơ để mở cửa
            self._run_motor_open()
            print("[INFO] Door is opening...")

            # Sử dụng thời gian mở mặc định nếu không được chỉ định
            open_time = duration if duration is not None else self.open_duration

            # Tạo timer tự động đóng cửa
            self.auto_close_timer = threading.Timer(open_time, self.close_door)
            self.auto_close_timer.start()
            print(f"[INFO] Door will remain open for {open_time} seconds before auto-closing")

    def close_door(self):
        """Đóng cửa"""
        with self.lock:
            # Nếu cửa đã đóng, không làm gì cả
            if not self.door_open and not self.in_transition:
                print("[DEBUG] Door already closed, not activating motor")
                return

            # Nếu cửa đang trong quá trình chuyển tiếp, không thực hiện hành động
            if self.in_transition:
                print("[DEBUG] Door is in transition, cannot close now")
                return

            # Hủy timer nếu còn tồn tại
            if self.auto_close_timer:
                self.auto_close_timer.cancel()
                self.auto_close_timer = None

            # Đánh dấu cửa đang trong quá trình đóng
            self.closing_door = True
            print("[INFO] Door is closing...")

            # Chạy động cơ để đóng cửa
            self._run_motor_close()

    def is_door_open(self):
        """Trả về trạng thái cửa (mở hay đóng)"""
        return self.door_open

    def is_door_in_transition(self):
        """Trả về true nếu cửa đang trong quá trình mở hoặc đóng"""
        return self.in_transition

    def get_last_open_time(self):
        """Trả về thời điểm cuối cùng cửa được mở"""
        return self.last_open_time

    def cleanup(self):
        """Giải phóng tài nguyên khi kết thúc và đảm bảo cửa đóng"""
        print("[INFO] Cleaning up door controller resources...")

        # Hủy timers nếu còn tồn tại
        if self.auto_close_timer:
            self.auto_close_timer.cancel()
            self.auto_close_timer = None

        if self.motor_timer:
            self.motor_timer.cancel()
            self.motor_timer = None

        # Đảm bảo cửa đóng trước khi tắt
        if self.door_open or self.in_transition:
            print("[INFO] Ensuring door is closed before shutdown...")
            try:
                # Đóng cửa ngay lập tức
                if not self.simulation_mode:
                    # Đảm bảo dừng motor trước
                    self._stop_motor()
                    time.sleep(0.1)

                    # Chạy motor theo chiều đóng cửa
                    print("[INFO] Running motor to close door before shutdown...")
                    GPIO.output(self.pin_a1a, GPIO.LOW)
                    GPIO.output(self.pin_a2b, GPIO.HIGH)

                    # Chờ thời gian để đóng cửa (tăng thêm 20% thời gian để đảm bảo đóng hoàn toàn)
                    close_time = self.motor_run_time * 1.2
                    time.sleep(close_time)

                    # Dừng motor
                    GPIO.output(self.pin_a1a, GPIO.LOW)
                    GPIO.output(self.pin_a2b, GPIO.LOW)
                    print("[INFO] Door closed for shutdown")
                else:
                    print("[SIM] Door would be closed for shutdown")

                # Đặt trạng thái cửa là đóng
                self.door_open = False
                self.in_transition = False
                self.closing_door = False
            except Exception as e:
                print(f"[WARNING] Error closing door during shutdown: {e}")

        # Giải phóng tài nguyên GPIO
        if not self.simulation_mode:
            try:
                # Đảm bảo motor dừng
                GPIO.output(self.pin_a1a, GPIO.LOW)
                GPIO.output(self.pin_a2b, GPIO.LOW)
                GPIO.cleanup()
                print("[INFO] GPIO resources cleaned up")
            except Exception as e:
                print(f"[WARNING] Error cleaning up GPIO: {e}")