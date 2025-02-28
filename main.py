# main.py
import time
import cv2
import os

# Thiết lập biến môi trường để tránh lỗi với picamera2
os.environ["PICAMERA2_PREVIEW_DISPLAY"] = "null"

# Import các module tùy chỉnh
from face_recognizer import SimpleFaceRecognizer
from door_controller import DoorController
from ui_helper import UIHelper
import config


class FaceRecognitionDoorSystem:
    def __init__(self):
        # Khởi tạo camera sử dụng OpenCV thay vì picamera2
        print("[INFO] Khởi tạo camera...")
        self.camera = cv2.VideoCapture(0)  # Sử dụng camera đầu tiên

        if not self.camera.isOpened():
            print("[ERROR] Không thể mở camera. Vui lòng kiểm tra kết nối.")
            exit(1)

        # Thiết lập độ phân giải camera
        self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
        self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)

        # Khởi tạo bộ nhận diện khuôn mặt
        self.face_recognizer = SimpleFaceRecognizer(threshold=config.RECOGNITION_THRESHOLD)
        self.face_recognizer.load_employee_db(config.MODEL_PATH)

        # Khởi tạo điều khiển cửa
        self.door_controller = DoorController(
            pin_a1a=config.MOTOR_PIN_A1A,
            pin_a2b=config.MOTOR_PIN_A2B
        )

        # Khởi tạo trình hỗ trợ UI
        self.ui_helper = UIHelper()
        self.ui_helper.max_frames = config.MAX_STABLE_FRAMES

        print("[INFO] Hệ thống nhận diện khuôn mặt đã được khởi tạo")

    def process_frame(self, frame):
        # Tạo giao diện người dùng và lấy vị trí khung nhận diện
        processed_frame, (box_x, box_y, box_width, box_height) = self.ui_helper.draw_ui(
            frame,
            self.door_controller.is_door_open()
        )

        # Trích xuất vùng khuôn mặt từ khung
        face_region = frame[box_y:box_y + box_height, box_x:box_x + box_width]

        if face_region.size > 0:  # Đảm bảo vùng cắt hợp lệ
            name, confidence = self.face_recognizer.recognize(face_region)

            if name is not None:
                # Cập nhật UI với kết quả nhận diện
                processed_frame, _ = self.ui_helper.draw_ui(
                    frame,
                    self.door_controller.is_door_open(),
                    name=name,
                    confidence=confidence
                )

                # Kiểm tra xem có phải ID được ủy quyền và nhận diện ổn định không
                if name in config.AUTHORIZED_IDS and self.ui_helper.is_stable_detection(name):
                    # Kiểm tra các điều kiện để mở cửa
                    current_time = time.time()
                    last_open_time = self.door_controller.get_last_open_time()

                    if not self.door_controller.is_door_open() and (
                            current_time - last_open_time) >= config.MIN_OPEN_INTERVAL:
                        self.door_controller.open_door()
                    elif self.door_controller.is_door_open() and (
                            current_time - last_open_time) >= config.DOOR_OPEN_DURATION:
                        self.door_controller.close_door()
            else:
                # Cập nhật UI khi không nhận diện được
                processed_frame, _ = self.ui_helper.draw_ui(
                    frame,
                    self.door_controller.is_door_open(),
                    name=None
                )

        return processed_frame

    def run(self):
        """Chạy hệ thống nhận diện khuôn mặt"""
        try:
            print("[INFO] Đang khởi động hệ thống nhận diện khuôn mặt...")

            while True:
                # Lấy khung hình từ camera
                ret, frame = self.camera.read()

                if not ret:
                    print("[ERROR] Không thể đọc khung hình từ camera.")
                    break

                # Xử lý khung hình và hiển thị kết quả
                processed_frame = self.process_frame(frame)

                # Hiển thị khung hình
                cv2.imshow('Hệ thống Mở cửa bằng Nhận diện khuôn mặt', processed_frame)

                # Thoát nếu nhấn phím 'q'
                if cv2.waitKey(1) == ord('q'):
                    break

        except KeyboardInterrupt:
            print("[INFO] Đã dừng hệ thống bởi người dùng")
        except Exception as e:
            print(f"[ERROR] Lỗi không mong muốn: {e}")
        finally:
            self.cleanup()

    def cleanup(self):
        """Dọn dẹp tài nguyên khi kết thúc"""
        # Giải phóng camera
        self.camera.release()
        cv2.destroyAllWindows()

        # Giải phóng tài nguyên GPIO
        self.door_controller.cleanup()

        print("[INFO] Hệ thống đã dừng và dọn dẹp tài nguyên")


if __name__ == "__main__":
    # Khởi tạo và chạy hệ thống
    try:
        door_system = FaceRecognitionDoorSystem()
        door_system.run()
    except Exception as e:
        print(f"[ERROR] Lỗi khi khởi động hệ thống: {e}")