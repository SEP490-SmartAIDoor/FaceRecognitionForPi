import cv2
import time
import collections
import numpy as np

class UIHelper:
    def __init__(self, max_frames=10, camera_type="ENTRY"):
        # Camera type (ENTRY or EXIT)
        self.camera_type = camera_type.upper()

        # Buffer for recent detections
        self.detection_buffer = collections.deque(maxlen=max_frames)
        self.max_frames = max_frames

        # Font settings (dùng font mặc định của OpenCV)
        self.font = cv2.FONT_HERSHEY_SIMPLEX
        self.font_scale = 0.7
        self.text_color = (255, 255, 255)  # White
        self.text_thickness = 2

        # Colors cho trạng thái cửa
        self.door_open_color = (152, 195, 121)    # Green
        self.door_closed_color = (224, 108, 117)  # Red

        # UI Theme (các màu cho status, accent,…)
        self.accent_color = (97, 175, 239)
        self.secondary_color = (152, 195, 121)
        self.warning_color = (229, 192, 123)
        self.error_color = (224, 108, 117)

        # Các biến khác
        self.last_update_time = time.time()

    def draw_ui(self, frame, door_open=False, name=None, confidence=0, access_status=None, status_message=None):
        """
        Vẽ UI lên frame với các yêu cầu:
          - Không vẽ detection box và scan line.
          - Vẽ trạng thái cửa ("DOOR CLOSED" hoặc "DOOR OPENED") nằm ở góc trái trên, bên ngoài khu vực chính.
          - Bỏ nhãn "ENTRY CAMERA".
          - Hiển thị tên người dùng (nếu nhận diện) bên dưới, nếu chưa nhận diện hiển thị "Đang kiểm tra..."
        """
        height, width = frame.shape[:2]
        display_frame = frame.copy()

        # --- Vẽ trạng thái cửa ở góc trái trên ---
        status_position = (35, 35)  # Vị trí của vòng tròn
        cv2.circle(display_frame, status_position, 10, self.door_open_color if door_open else self.door_closed_color, -1)
        door_status = "DOOR OPENED" if door_open else "DOOR CLOSED"
        cv2.putText(display_frame, door_status, (50, 42),
                    self.font, 0.7, self.door_open_color if door_open else self.door_closed_color, 2, cv2.LINE_AA)

        # --- Nếu camera là EXIT, hiển thị nhãn "EXIT CAMERA" ở góc trên bên phải ---
        if self.camera_type != "ENTRY":
            cv2.putText(display_frame, "EXIT CAMERA", (width - 200, 30),
                        self.font, 0.8, (229, 192, 123), 2, cv2.LINE_AA)

        # --- Hiển thị access status ở giữa phía trên (nếu có) ---
        if access_status:
            if access_status == "AUTHORIZED":
                status_color = (0, 255, 0)  # Green
                auth_text = "ACCESS GRANTED"
            elif access_status == "DENIED":
                status_color = (0, 0, 255)  # Red
                auth_text = "ACCESS DENIED"
            else:
                status_color = (0, 165, 255)  # Orange
                auth_text = "VERIFYING ACCESS..."
            cv2.putText(display_frame, auth_text, (int(width / 2) - 150, 30),
                        self.font, 0.8, status_color, 2, cv2.LINE_AA)
            if status_message and status_message.strip():
                clean_message = ''.join(c if ord(c) < 128 else '_' for c in status_message)
                if len(clean_message) > 40:
                    words = clean_message.split()
                    first_line = []
                    second_line = []
                    char_count = 0
                    for word in words:
                        if char_count + len(word) < 40:
                            first_line.append(word)
                            char_count += len(word) + 1
                        else:
                            second_line.append(word)
                    cv2.putText(display_frame, ' '.join(first_line), (30, 60),
                                self.font, 0.6, status_color, 2, cv2.LINE_AA)
                    if second_line:
                        cv2.putText(display_frame, ' '.join(second_line), (30, 90),
                                    self.font, 0.6, status_color, 2, cv2.LINE_AA)
                else:
                    cv2.putText(display_frame, clean_message, (30, 60),
                                self.font, 0.6, status_color, 2, cv2.LINE_AA)

        # --- Hiển thị tên người dùng bên dưới (chỉ hiển thị tên) ---
        if name is not None:
            bottom_text = name
        else:
            bottom_text = "Vui long de khuon mat gan khung trang"
        cv2.putText(display_frame, bottom_text, (30, height - 30),
                    self.font, 0.7, (255, 255, 255), 2, cv2.LINE_AA)

        # --- Vẽ viền ngoài cho frame (với các góc nổi bật) ---
        border_color = (255, 255, 255)
        border_thickness = 2
        corner_length = 40

        cv2.rectangle(display_frame, (0, 0), (width - 1, height - 1), (0, 0, 0), 3)
        cv2.rectangle(display_frame, (2, 2), (width - 3, height - 3), (255, 255, 255), 1)

        # Góc trên trái
        cv2.line(display_frame, (20, 20), (20 + corner_length, 20), border_color, border_thickness)
        cv2.line(display_frame, (20, 20), (20, 20 + corner_length), border_color, border_thickness)
        # Góc trên phải
        cv2.line(display_frame, (width - 20, 20), (width - 20 - corner_length, 20), border_color, border_thickness)
        cv2.line(display_frame, (width - 20, 20), (width - 20, 20 + corner_length), border_color, border_thickness)
        # Góc dưới trái
        cv2.line(display_frame, (20, height - 20), (20 + corner_length, height - 20), border_color, border_thickness)
        cv2.line(display_frame, (20, height - 20), (20, height - 20 - corner_length), border_color, border_thickness)
        # Góc dưới phải
        cv2.line(display_frame, (width - 20, height - 20), (width - 20 - corner_length, height - 20), border_color, border_thickness)
        cv2.line(display_frame, (width - 20, height - 20), (width - 20, height - 20 - corner_length), border_color, border_thickness)

        # Trả về processed frame và một tuple dummy cho detection box (để không gây lỗi unpack)
        return display_frame, (0, 0, 0, 0)

    def is_stable_detection(self, current_name):
        """
        Kiểm tra nhận diện ổn định qua nhiều khung hình.
        Trả về True nếu nhận diện đủ ổn định để xử lý.
        """
        if current_name is None or not self.detection_buffer:
            return False

        name_count = sum(1 for n in self.detection_buffer if n == current_name)
        buffer_size = len(self.detection_buffer)
        stability_threshold = max(int(buffer_size * 0.5), 2)
        print(f"[DEBUG] Stability check: {name_count}/{buffer_size} matches for {current_name}, threshold: {stability_threshold}")
        return name_count >= stability_threshold
