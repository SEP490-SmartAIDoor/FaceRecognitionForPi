# ui_helper.py
import cv2
import time

class UIHelper:
    def __init__(self):
        self.frame_count = 0
        self.start_time = time.time()
        self.fps = 0
        self.detected_names = []
        self.max_frames = 3  # Số frame liên tiếp để xác nhận nhận diện ổn định

    def calculate_fps(self):
        """Tính toán FPS hiện tại"""
        self.frame_count += 1
        elapsed_time = time.time() - self.start_time
        if elapsed_time > 1:
            self.fps = self.frame_count / elapsed_time
            self.frame_count = 0
            self.start_time = time.time()
        return self.fps

    def is_stable_detection(self, name):
        """Kiểm tra xem nhận diện có ổn định không (xuất hiện trong nhiều frame liên tiếp)"""
        self.detected_names.append(name)
        if len(self.detected_names) > self.max_frames:
            self.detected_names.pop(0)
        return self.detected_names.count(name) >= self.max_frames

    def draw_ui(self, frame, door_open, name=None, confidence=None):
        """Vẽ giao diện người dùng lên khung hình"""
        processed_frame = frame.copy()
        frame_height, frame_width = frame.shape[:2]

        # Vẽ khung nhận diện ở giữa màn hình
        box_width = int(frame_width * 0.6)
        box_height = int(frame_height * 0.8)
        box_x = (frame_width - box_width) // 2
        box_y = (frame_height - box_height) // 2

        # Vẽ khung màu trắng
        cv2.rectangle(processed_frame,
                      (box_x, box_y),
                      (box_x + box_width, box_y + box_height),
                      (255, 255, 255), 2)

        # Thêm text hướng dẫn
        cv2.putText(processed_frame, "Đưa khuôn mặt vào khung",
                    (box_x, box_y - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

        # Hiển thị thông tin nhận diện nếu có
        if name is not None:
            # Hiển thị tên và độ tin cậy
            cv2.putText(processed_frame, f"ID: {name}",
                        (box_x, box_y + box_height + 25),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

            if confidence is not None:
                cv2.putText(processed_frame, f"Confidence: {confidence:.2f}",
                            (box_x, box_y + box_height + 50),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        else:
            # Hiển thị thông báo khi không nhận diện được
            cv2.putText(processed_frame, "Không nhận diện được",
                        (box_x, box_y + box_height + 25),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

        # Hiển thị FPS
        current_fps = self.calculate_fps()
        cv2.putText(processed_frame, f"FPS: {current_fps:.1f}",
                    (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

        # Hiển thị trạng thái cửa
        door_status = "Đang mở" if door_open else "Đang đóng"
        cv2.putText(processed_frame, f"Trạng thái cửa: {door_status}",
                    (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                    (0, 255, 0) if door_open else (0, 0, 255), 2)

        return processed_frame, (box_x, box_y, box_width, box_height)