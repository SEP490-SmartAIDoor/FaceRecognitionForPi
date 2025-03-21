# ui_helper.py
import cv2
import time
import collections
import numpy as np


class UIHelper:
    def __init__(self, max_frames=10, camera_type="ENTRY"):
        # Camera type (ENTRY or EXIT)
        self.camera_type = camera_type.upper()

        # Size for the detection box
        self.box_width = 300
        self.box_height = 400

        # Buffer to keep track of recent detections
        self.detection_buffer = collections.deque(maxlen=max_frames)
        self.max_frames = max_frames

        # Font settings
        self.font = cv2.FONT_HERSHEY_SIMPLEX
        self.font_scale = 0.7
        self.text_color = (255, 255, 255)  # White
        self.text_thickness = 2
        self.line_thickness = 2

        # Colors
        self.box_color_default = (255, 255, 0)  # Yellow
        self.box_color_success = (0, 255, 0)  # Green
        self.box_color_warning = (0, 165, 255)  # Orange
        self.box_color_error = (0, 0, 255)  # Red

        # UI Theme colors
        self.bg_color = (40, 44, 52)  # Dark background
        self.accent_color = (97, 175, 239)  # Blue accent
        self.secondary_color = (152, 195, 121)  # Green secondary
        self.warning_color = (229, 192, 123)  # Yellow warning
        self.error_color = (224, 108, 117)  # Red error

        # Status indicators
        self.door_open_color = (152, 195, 121)  # Green
        self.door_closed_color = (224, 108, 117)  # Red

        # Timestamp for last UI update
        self.last_update_time = time.time()

        # Animation variables
        self.animation_counter = 0
        self.pulse_size = 0
        self.pulse_direction = 1

    def draw_ui(self, frame, door_open=False, name=None, confidence=0, access_status=None, status_message=None):
        """
        Draw UI elements on the frame

        Args:
            frame: The camera frame to draw on
            door_open: Boolean indicating if door is open
            name: Employee name if detected
            confidence: Confidence score (0-1)
            access_status: Status string ("AUTHORIZED", "DENIED", "VERIFYING")
            status_message: Message from API about access status
        """
        height, width = frame.shape[:2]

        # Calculate box position (centered)
        box_x = (width - self.box_width) // 2
        box_y = (height - self.box_height) // 2

        # Create a copy of the frame for our display
        display_frame = frame.copy()

        # Update animation counter
        self.animation_counter = (self.animation_counter + 1) % 30
        self.pulse_size += self.pulse_direction
        if self.pulse_size >= 10 or self.pulse_size <= 0:
            self.pulse_direction *= -1

        # Draw center detection box with simple white lines
        box_color = (255, 255, 255)  # White box

        # Simple rectangular box in the center
        cv2.rectangle(display_frame,
                      (box_x, box_y),
                      (box_x + self.box_width, box_y + self.box_height),
                      box_color, 1)  # Thin line

        # Add scan line animation (moving horizontal line)
        scan_position = (box_y + int(self.animation_counter * (self.box_height / 30))) % self.box_height
        cv2.line(display_frame,
                 (box_x, box_y + scan_position),
                 (box_x + self.box_width, box_y + scan_position),
                 (0, 255, 0), 1)  # Green scan line

        # Determine camera type text and colors
        if self.camera_type == "ENTRY":
            camera_type_text = "ENTRY CAMERA"
            camera_type_color = (97, 175, 239)  # Blue
        else:  # EXIT
            camera_type_text = "EXIT CAMERA"
            camera_type_color = (229, 192, 123)  # Yellow

        # Display camera type at the top
        cv2.putText(display_frame, camera_type_text,
                    (width - 200, 30), self.font, 0.8, camera_type_color, 2)

        # Door status with icon
        door_status = "DOOR OPEN" if door_open else "DOOR CLOSED"
        door_color = self.door_open_color if door_open else self.door_closed_color

        # Draw door status indicator (circle + text)
        cv2.circle(display_frame, (20, 30), 10, door_color, -1)
        cv2.putText(display_frame, door_status,
                    (40, 35), self.font, 0.6, door_color, 2)

        # Add to detection buffer for stability calculation
        if name is not None:
            self.detection_buffer.append(name)
        else:
            self.detection_buffer.append(None)

        # Handle access status display
        if access_status:
            if access_status == "AUTHORIZED":
                status_color = (0, 255, 0)  # Green
                if self.camera_type == "ENTRY":
                    auth_text = "ACCESS GRANTED - ENTRY"
                else:
                    auth_text = "ACCESS GRANTED - EXIT"
            elif access_status == "DENIED":
                status_color = (0, 0, 255)  # Red
                auth_text = "ACCESS DENIED"
            else:  # VERIFYING or other
                status_color = (0, 165, 255)  # Orange
                auth_text = "VERIFYING ACCESS..."

            # Display access status at top center
            cv2.putText(display_frame, auth_text,
                        (int(width / 2) - 150, 30),
                        self.font, 0.8, status_color, 2)

            # Display status message if available (under the access status)
            if status_message and status_message.strip():
                # Replace non-ASCII characters with their closest ASCII equivalent
                # This helps with displaying Vietnamese text that might not render correctly
                clean_message = ''.join(c if ord(c) < 128 else '_' for c in status_message)

                # Split long messages to fit on screen
                if len(clean_message) > 40:
                    # Basic word splitting for long messages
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

                    # Display first line
                    cv2.putText(display_frame, ' '.join(first_line),
                                (30, 60), self.font, 0.6, status_color, 2)

                    # Display second line if needed
                    if second_line:
                        cv2.putText(display_frame, ' '.join(second_line),
                                    (30, 90), self.font, 0.6, status_color, 2)
                else:
                    # Display single line message
                    cv2.putText(display_frame, clean_message,
                                (30, 60), self.font, 0.6, status_color, 2)

        # Display name at bottom when face is detected
        if name is not None:
            conf_percent = int(confidence * 100)

            # Bottom display
            bottom_text = f"Employee: {name} | Match: {conf_percent}%"

            # Draw at bottom of frame
            cv2.putText(display_frame, bottom_text,
                        (30, height - 30), self.font, 0.7, (255, 255, 255), 2)
        else:
            # Display "Scanning..." when no face is found
            if self.camera_type == "ENTRY":
                status_text = "SCANNING FOR ENTRY..."
            else:
                status_text = "SCANNING FOR EXIT..."

            # Draw status at bottom of frame
            cv2.putText(display_frame, status_text,
                        (30, height - 30), self.font, 0.7, (255, 255, 255), 2)

        # Draw camera frame with four angle corners like surveillance camera
        border_color = (255, 255, 255)  # White border
        border_thickness = 2
        corner_length = 40

        # Draw outer frame
        cv2.rectangle(display_frame, (0, 0), (width - 1, height - 1), (0, 0, 0), 3)
        cv2.rectangle(display_frame, (2, 2), (width - 3, height - 3), (255, 255, 255), 1)

        # Top-left corner
        cv2.line(display_frame, (20, 20), (20 + corner_length, 20), border_color, border_thickness)
        cv2.line(display_frame, (20, 20), (20, 20 + corner_length), border_color, border_thickness)

        # Top-right corner
        cv2.line(display_frame, (width - 20, 20), (width - 20 - corner_length, 20), border_color, border_thickness)
        cv2.line(display_frame, (width - 20, 20), (width - 20, 20 + corner_length), border_color, border_thickness)

        # Bottom-left corner
        cv2.line(display_frame, (20, height - 20), (20 + corner_length, height - 20), border_color, border_thickness)
        cv2.line(display_frame, (20, height - 20), (20, height - 20 - corner_length), border_color, border_thickness)

        # Bottom-right corner
        cv2.line(display_frame, (width - 20, height - 20), (width - 20 - corner_length, height - 20), border_color,
                 border_thickness)
        cv2.line(display_frame, (width - 20, height - 20), (width - 20, height - 20 - corner_length), border_color,
                 border_thickness)

        # Return the processed frame and box position
        return display_frame, (box_x, box_y, self.box_width, self.box_height)

    def is_stable_detection(self, current_name):
        """
        Kiểm tra xem nhận diện hiện tại có ổn định qua nhiều khung hình không
        Trả về True nếu nhận diện đủ ổn định để thực hiện hành động
        """
        # Nếu không có tên được cung cấp, trả về False
        if current_name is None:
            return False

        # Thêm kiểm tra xem buffer có phần tử không (mà không yêu cầu đủ max_frames)
        if not self.detection_buffer:
            return False

        # Đếm số lần xuất hiện của tên hiện tại trong buffer
        name_count = sum(1 for name in self.detection_buffer if name == current_name)

        # Tính toán ngưỡng ổn định dựa trên số phần tử thực trong buffer
        buffer_size = len(self.detection_buffer)

        # Điều chỉnh ngưỡng ổn định - chỉ cần 50% thay vì 70%
        stability_threshold = max(int(buffer_size * 0.5), 2)  # Ít nhất 2 khung hình hoặc 50%

        # Thêm debug để xem giá trị
        print(f"[DEBUG] Stability check: {name_count}/{buffer_size} matches for {current_name}, " +
              f"threshold: {stability_threshold}, stable: {name_count >= stability_threshold}")

        return name_count >= stability_threshold