#!/usr/bin/env python3
# test_button.py - Test script để kiểm tra nút nhấn mở cửa
import time
import sys
import signal
import config
from door_controller import DoorController
from button_controller import ButtonController

# Khởi tạo các bộ điều khiển
door_controller = None
button_controller = None


def setup():
    """Thiết lập và khởi tạo cho test"""
    global door_controller, button_controller

    print("===== BẮT ĐẦU KIỂM TRA NÚT NHẤN MỞ CỬA =====")
    print(f"Chân GPIO nút nhấn: {config.OPEN_DOOR_BUTTON_PIN}")
    print(f"Thời gian motor chạy: {config.MOTOR_RUN_TIME} giây")
    print(f"Thời gian giữ cửa mở: {config.DOOR_OPEN_DURATION} giây")
    print("=============================================")

    # Khởi tạo điều khiển cửa
    door_controller = DoorController(
        pin_a1a=config.MOTOR_PIN_A1A,
        pin_a2b=config.MOTOR_PIN_A2B,
        open_duration=config.DOOR_OPEN_DURATION,
        motor_run_time=config.MOTOR_RUN_TIME
    )

    # Khởi tạo điều khiển nút nhấn
    button_controller = ButtonController(
        button_pin=config.OPEN_DOOR_BUTTON_PIN,
        door_controller=door_controller,
        debounce_time=0.3  # Thời gian chống dội 300ms
    )

    print("[TEST] Hệ thống đã sẵn sàng để kiểm tra...")


def cleanup(signum=None, frame=None):
    """Dọn dẹp tài nguyên khi kết thúc test"""
    print("\n[TEST] Đang dừng kiểm tra và giải phóng tài nguyên...")

    if button_controller:
        button_controller.cleanup()

    if door_controller:
        door_controller.cleanup()

    print("[TEST] Kiểm tra kết thúc.")
    sys.exit(0)


def simulate_button_press():
    """Mô phỏng việc nhấn nút nếu đang trong chế độ mô phỏng"""
    if button_controller:
        button_controller.simulate_button_press()
        return True
    return False


def main():
    """Hàm chính để test nút nhấn"""
    try:
        # Thiết lập
        setup()

        # Đăng ký handlers cho tín hiệu tắt
        signal.signal(signal.SIGINT, cleanup)  # Ctrl+C
        signal.signal(signal.SIGTERM, cleanup)  # Terminate signal

        print("[TEST] Nhấn nút để mở cửa hoặc Ctrl+C để kết thúc...")
        print("[TEST] Trong chế độ mô phỏng, sẽ tự động nhấn nút sau mỗi 10 giây.")

        simulation_counter = 0

        # Loop chính
        while True:
            time.sleep(1)
            simulation_counter += 1

            # Trong chế độ mô phỏng, tự động "nhấn" nút sau mỗi 10 giây
            if simulation_counter >= 10:
                print("[TEST] Đang mô phỏng nhấn nút...")
                if simulate_button_press():
                    print("[TEST] Đã mô phỏng nhấn nút thành công.")
                simulation_counter = 0

    except Exception as e:
        print(f"[ERROR] Lỗi không mong muốn: {e}")
    finally:
        # Dọn dẹp
        cleanup()


if __name__ == "__main__":
    main()