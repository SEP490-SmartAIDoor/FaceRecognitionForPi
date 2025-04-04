# button_controller.py
import time
import threading
import os
import sys

# Kiểm tra nếu chạy trong môi trường giả lập
SIMULATION_MODE = os.environ.get('DOOR_SIMULATION', 'false').lower() == 'true'

# Import GPIO từ file door_controller để tránh import lại
from door_controller import GPIO, GPIO_MODE, DummyGPIO, SIMULATION_MODE as DOOR_SIMULATION_MODE


class ButtonController:
    def __init__(self, button_pin, door_controller, debounce_time=0.5):
        """
        Khởi tạo bộ điều khiển nút nhấn

        :param button_pin: Chân GPIO kết nối với nút nhấn
        :param door_controller: Đối tượng DoorController để điều khiển khi nút được nhấn
        :param debounce_time: Thời gian chống dội (giây)
        """
        self.button_pin = button_pin
        self.door_controller = door_controller
        self.debounce_time = debounce_time
        self.last_press_time = 0
        self.simulation_mode = SIMULATION_MODE or DOOR_SIMULATION_MODE
        self.gpio_mode = GPIO_MODE
        self.running = False
        self.monitor_thread = None

        # Thiết lập GPIO cho nút nhấn
        if not self.simulation_mode:
            try:
                # Thiết lập nút nhấn với điện trở kéo lên (pull-up)
                GPIO.setup(self.button_pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

                # Đăng ký sự kiện cho nút nhấn (falling edge vì pull-up)
                GPIO.add_event_detect(
                    self.button_pin,
                    GPIO.FALLING,
                    callback=self._button_callback,
                    bouncetime=int(self.debounce_time * 1000)
                )
                print(f"[INFO] Button controller initialized on pin {self.button_pin}")
            except Exception as e:
                print(f"[WARNING] Error setting up button GPIO: {e}")
                self.simulation_mode = True
                # Nếu add_event_detect không được hỗ trợ, sử dụng polling
                self._setup_polling()
        else:
            print(f"[SIM] Button controller initialized in simulation mode")
            # Trong chế độ mô phỏng, thiết lập polling thread giả lập
            self._setup_polling()

    def _setup_polling(self):
        """Thiết lập thread để kiểm tra trạng thái nút nhấn định kỳ (polling)"""
        self.running = True
        self.monitor_thread = threading.Thread(target=self._button_monitor, daemon=True)
        self.monitor_thread.start()
        print(f"[INFO] Button monitoring thread started (polling mode)")

    def _button_monitor(self):
        """Thread để monitor trạng thái nút nhấn khi không hỗ trợ interrupts"""
        prev_state = GPIO.HIGH  # Trạng thái trước đó của nút (mặc định HIGH vì pull-up)

        while self.running:
            try:
                # Đọc trạng thái nút nhấn
                if self.simulation_mode:
                    # Trong chế độ mô phỏng, không thực sự đọc GPIO
                    time.sleep(0.1)
                    continue

                # Đọc trạng thái thực tế của nút
                current_state = GPIO.input(self.button_pin)

                # Phát hiện thay đổi trạng thái từ HIGH sang LOW (nút được nhấn)
                if prev_state == GPIO.HIGH and current_state == GPIO.LOW:
                    self._button_callback(self.button_pin)

                # Cập nhật trạng thái trước đó
                prev_state = current_state

                # Giảm tải CPU
                time.sleep(0.05)  # 50ms là đủ cho hầu hết ứng dụng nút nhấn
            except Exception as e:
                print(f"[WARNING] Error in button monitor thread: {e}")
                time.sleep(0.1)

    def _button_callback(self, channel):
        """Xử lý sự kiện khi nút được nhấn"""
        current_time = time.time()

        # Kiểm tra xem đã đủ thời gian chống dội chưa
        if current_time - self.last_press_time > self.debounce_time:
            self.last_press_time = current_time
            print(f"[INFO] Button pressed on pin {channel}")

            # Kích hoạt mở cửa hoặc reset thời gian
            if self.door_controller:
                if self.door_controller.is_door_open():
                    # Nếu cửa đang mở, reset thời gian giữ cửa
                    print("[INFO] Door already open, resetting open duration")

                    # Hủy timer hiện tại nếu tồn tại
                    if hasattr(self.door_controller, 'auto_close_timer') and self.door_controller.auto_close_timer:
                        self.door_controller.auto_close_timer.cancel()
                        self.door_controller.auto_close_timer = None

                    # Tạo timer mới để tự động đóng cửa sau thời gian mở
                    self.door_controller.auto_close_timer = threading.Timer(
                        self.door_controller.open_duration,
                        self.door_controller.close_door
                    )
                    self.door_controller.auto_close_timer.start()
                    print(f"[INFO] Door will remain open for {self.door_controller.open_duration} more seconds")

                elif not self.door_controller.is_door_in_transition():
                    # Nếu cửa đóng và không trong quá trình chuyển tiếp, mở cửa
                    print("[INFO] Opening door by button press")
                    self.door_controller.open_door()

                else:
                    print("[INFO] Door is in transition, cannot process button press")
            else:
                print("[WARNING] Door controller not available")

    def simulate_button_press(self):
        """Mô phỏng việc nhấn nút (hữu ích cho testing)"""
        print("[SIM] Simulating button press")
        self._button_callback(self.button_pin)

    def cleanup(self):
        """Giải phóng tài nguyên khi kết thúc"""
        print("[INFO] Cleaning up button controller resources...")

        # Dừng thread monitor nếu đang chạy
        self.running = False
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=1.0)

        # Xóa event detection nếu đã thiết lập
        if not self.simulation_mode:
            try:
                GPIO.remove_event_detect(self.button_pin)
                print(f"[INFO] Button event detection removed from pin {self.button_pin}")
            except Exception as e:
                print(f"[WARNING] Error removing button event detection: {e}")


# Kiểm tra nếu script được chạy trực tiếp
if __name__ == "__main__":
    # Module test code
    print("Button Controller Test")


    # Tạo một đối tượng giả để test
    class DummyDoorController:
        def open_door(self, duration=None):
            print(f"[DUMMY] Door would be opened for {duration if duration else 'default'} seconds")


    # Sử dụng chân GPIO từ biến môi trường hoặc mặc định
    button_pin = int(os.environ.get('BUTTON_PIN', '17'))

    # Khởi tạo dummy door controller và button controller
    door_ctrl = DummyDoorController()
    button_ctrl = ButtonController(button_pin, door_ctrl)

    try:
        print("Press the button to test or Ctrl+C to exit...")
        while True:
            time.sleep(1)

            # Trong chế độ mô phỏng, giả lập nhấn nút sau mỗi 5 giây
            if SIMULATION_MODE and time.time() % 5 < 0.1:
                button_ctrl.simulate_button_press()

    except KeyboardInterrupt:
        print("\nTest finished by user")
    finally:
        button_ctrl.cleanup()