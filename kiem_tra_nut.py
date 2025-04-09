#!/usr/bin/env python3
# fixed_lgpio_button_test.py - Script kiểm tra nút bấm đã sửa cho Raspberry Pi 5 với lgpio

import time
import sys
import threading

# Nếu lgpio không có sẵn, chạy mô phỏng
try:
    import lgpio

    LGPIO_AVAILABLE = True
    print("[INFO] Đã import thành công thư viện lgpio")
except ImportError:
    LGPIO_AVAILABLE = False
    print("[WARNING] Không tìm thấy thư viện lgpio - chạy ở chế độ mô phỏng")

# Cấu hình chân nút bấm
BUTTON_PIN = 17  # Chân GPIO cho nút bấm mở cửa


class ButtonTest:
    def __init__(self):
        self.button_pin = BUTTON_PIN
        self.chip = None
        self.running = True
        self.setup()

    def setup(self):
        if not LGPIO_AVAILABLE:
            print("[WARNING] lgpio không khả dụng, chạy ở chế độ mô phỏng")
            return

        try:
            # Mở GPIO chip
            self.chip = lgpio.gpiochip_open(0)

            # Cấu hình chân GPIO là input (không cần flags)
            # Lưu ý: lgpio không hỗ trợ SET_BIAS_PULL_UP như vậy
            # Đối với Raspberry Pi 5 với lgpio, chúng ta sẽ cấu hình đầu vào cơ bản
            lgpio.gpio_claim_input(self.chip, self.button_pin)
            print(f"[INFO] Đã thiết lập nút bấm ở chân {self.button_pin}")
            print("[INFO] Với lgpio, cần đảm bảo có điện trở kéo lên vật lý được kết nối với nút")

            # Bắt đầu polling thread để theo dõi nút
            self.monitoring_thread = threading.Thread(target=self.monitor_button, daemon=True)
            self.monitoring_thread.start()
            print("[INFO] Đã bắt đầu thread theo dõi nút bấm")

        except Exception as e:
            print(f"[ERROR] Lỗi thiết lập GPIO: {e}")

    def monitor_button(self):
        """Thread để theo dõi trạng thái nút bấm bằng polling"""
        print("[INFO] Theo dõi nút bấm...")

        # Lưu trạng thái trước đó để phát hiện thay đổi
        last_state = 1  # Với pull-up, trạng thái mặc định là 1 (HIGH)

        while self.running:
            try:
                # Đọc trạng thái nút
                current_state = lgpio.gpio_read(self.chip, self.button_pin)

                # Phát hiện thay đổi trạng thái từ 1->0 (nút được nhấn)
                if last_state == 1 and current_state == 0:
                    print(f"[INFO] Nút bấm được nhấn ở chân {self.button_pin}!")
                    print("[INFO] Hành động này sẽ kích hoạt mở cửa")
                    # Giả lập thời gian giữ nút để tránh phát hiện nhấn nhiều lần
                    time.sleep(0.3)

                # Phát hiện thay đổi trạng thái từ 0->1 (nút được nhả ra)
                elif last_state == 0 and current_state == 1:
                    print(f"[INFO] Nút bấm được nhả ra ở chân {self.button_pin}")

                # In trạng thái nút mỗi 2 giây (để debug)
                if int(time.time()) % 2 == 0:
                    print(f"[DEBUG] Trạng thái nút bấm: {current_state} (0=nhấn, 1=không nhấn)")
                    time.sleep(1)  # Tránh in nhiều lần

                # Cập nhật trạng thái cuối cùng
                last_state = current_state

                # Ngủ một chút để giảm tải CPU
                time.sleep(0.05)  # Poll mỗi 50ms

            except Exception as e:
                print(f"[ERROR] Lỗi khi theo dõi nút bấm: {e}")
                time.sleep(0.1)

    def cleanup(self):
        """Giải phóng tài nguyên GPIO khi kết thúc"""
        self.running = False
        time.sleep(0.2)  # Chờ thread dừng

        if LGPIO_AVAILABLE and self.chip is not None:
            try:
                lgpio.gpio_free(self.chip, self.button_pin)
                lgpio.gpiochip_close(self.chip)
                print("[INFO] Đã giải phóng tài nguyên GPIO")
            except Exception as e:
                print(f"[ERROR] Lỗi khi giải phóng tài nguyên: {e}")


# Chạy test nếu script được chạy trực tiếp
if __name__ == "__main__":
    print("=== Kiểm tra nút bấm với lgpio cho Raspberry Pi 5 ===")
    print("Nhấn nút kết nối với GPIO 17 để kiểm tra")
    print("Nhấn Ctrl+C để thoát")

    button_test = ButtonTest()

    try:
        # Giữ script chạy để tiếp tục theo dõi nút bấm
        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        print("\nKiểm tra kết thúc bởi người dùng")
    finally:
        button_test.cleanup()