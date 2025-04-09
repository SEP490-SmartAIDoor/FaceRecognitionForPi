#!/usr/bin/env python3
# simple_gpio_test.py
import time
import sys

try:
    import lgpio

    LGPIO_AVAILABLE = True
    print("[INFO] Đã nhận diện thư viện lgpio")
except ImportError:
    LGPIO_AVAILABLE = False
    print("[ERROR] Không thể import lgpio")
    sys.exit(1)

# Cấu hình chân GPIO để test
BUTTON_PIN = 17  # Thay đổi nếu bạn đang sử dụng chân khác

if __name__ == "__main__":
    print("=== Kiểm tra đơn giản trạng thái GPIO ===")

    try:
        # Mở kết nối GPIO
        chip = lgpio.gpiochip_open(0)

        # Cấu hình chân là input
        lgpio.gpio_claim_input(chip, BUTTON_PIN)
        print(f"[INFO] Đã cấu hình GPIO {BUTTON_PIN} là input")

        # Thử kích hoạt pull-up nội bộ (có thể không hoạt động trên tất cả các phiên bản lgpio)
        try:
            # Cấu hình 2 là BIAS_PULL_UP trên một số phiên bản (không phải tất cả)
            lgpio.gpio_claim_input(chip, BUTTON_PIN, 2)
            print("[INFO] Đã thử kích hoạt pull-up nội bộ (không đảm bảo hoạt động)")
        except:
            print("[INFO] Không thể kích hoạt pull-up nội bộ - cần điện trở kéo lên bên ngoài")

        print("\nĐang đọc trạng thái GPIO. Nhấn Ctrl+C để thoát.\n")
        print("Trạng thái 0 = LOW (nút được nhấn)")
        print("Trạng thái 1 = HIGH (nút không được nhấn)")
        print("-" * 50)

        counter = 0
        while True:
            # Đọc trạng thái GPIO
            state = lgpio.gpio_read(chip, BUTTON_PIN)

            # In kết quả mỗi giây
            print(f"GPIO {BUTTON_PIN} = {state} {'(NHẤN)' if state == 0 else '(KHÔNG NHẤN)'}")

            # In một thông báo gợi ý sau mỗi 5 lần đọc
            counter += 1
            if counter % 5 == 0:
                print("\nNếu luôn thấy 0 (NHẤN): Chân GPIO đang được kéo xuống GND")
                print("Nếu luôn thấy 1 (KHÔNG NHẤN): Chân GPIO đang được kéo lên với pull-up")
                print("Nếu thay đổi giữa 0 và 1 khi nhấn: Kết nối đúng!")
                print("-" * 50)

            time.sleep(1)

    except KeyboardInterrupt:
        print("\nKiểm tra kết thúc.")
    finally:
        if 'chip' in locals():
            try:
                lgpio.gpio_free(chip, BUTTON_PIN)
                lgpio.gpiochip_close(chip)
                print("[INFO] Đã giải phóng tài nguyên GPIO")
            except:
                pass