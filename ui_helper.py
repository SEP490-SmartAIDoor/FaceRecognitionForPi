# ui_helper.py
import cv2
import time
import collections
import numpy as np


class UIHelper:
    def __init__(self, max_frames=10):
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

    def draw_ui(self, frame, door_open=False, name=None, confidence=0):
        """Draw UI elements on the frame"""
        height, width = frame.shape[:2]

        # Calculate box position (centered)
        box_x = (width - self.box_width) // 2
        box_y = (height - self.box_height) // 2

        # Create a dark semi-transparent overlay for better contrast
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (width, height), self.bg_color, -1)

        # Apply the overlay with transparency
        alpha = 0.3  # Transparency factor
        display_frame = cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0)

        # Update animation counter
        self.animation_counter = (self.animation_counter + 1) % 30
        self.pulse_size += self.pulse_direction
        if self.pulse_size >= 10 or self.pulse_size <= 0:
            self.pulse_direction *= -1

        # Select box color based on detection status
        if name is not None and confidence >= 0.7:
            box_color = self.box_color_success
            status_color = self.secondary_color
        elif name is not None and confidence >= 0.5:
            box_color = self.box_color_warning
            status_color = self.warning_color
        else:
            box_color = self.box_color_default
            status_color = self.accent_color

        # Draw animated detection box with rounded corners
        # Main rectangle
        cv2.rectangle(display_frame,
                      (box_x, box_y),
                      (box_x + self.box_width, box_y + self.box_height),
                      box_color, self.line_thickness)

        # Corner indicators - animated pulse effect
        corner_size = 20 + self.pulse_size
        # Top-left corner
        cv2.line(display_frame, (box_x, box_y), (box_x + corner_size, box_y), box_color, self.line_thickness + 1)
        cv2.line(display_frame, (box_x, box_y), (box_x, box_y + corner_size), box_color, self.line_thickness + 1)
        # Top-right corner
        cv2.line(display_frame, (box_x + self.box_width, box_y), (box_x + self.box_width - corner_size, box_y),
                 box_color, self.line_thickness + 1)
        cv2.line(display_frame, (box_x + self.box_width, box_y), (box_x + self.box_width, box_y + corner_size),
                 box_color, self.line_thickness + 1)
        # Bottom-left corner
        cv2.line(display_frame, (box_x, box_y + self.box_height), (box_x + corner_size, box_y + self.box_height),
                 box_color, self.line_thickness + 1)
        cv2.line(display_frame, (box_x, box_y + self.box_height), (box_x, box_y + self.box_height - corner_size),
                 box_color, self.line_thickness + 1)
        # Bottom-right corner
        cv2.line(display_frame, (box_x + self.box_width, box_y + self.box_height),
                 (box_x + self.box_width - corner_size, box_y + self.box_height), box_color, self.line_thickness + 1)
        cv2.line(display_frame, (box_x + self.box_width, box_y + self.box_height),
                 (box_x + self.box_width, box_y + self.box_height - corner_size), box_color, self.line_thickness + 1)

        # Draw header bar
        header_height = 60
        cv2.rectangle(display_frame, (0, 0), (width, header_height), (30, 33, 39), -1)  # Dark header background

        # Draw title in header
        title_text = "Facial Recognition Access Control"
        title_size = cv2.getTextSize(title_text, self.font, 1.0, 2)[0]
        cv2.putText(display_frame, title_text,
                    ((width - title_size[0]) // 2, header_height // 2 + 10),
                    self.font, 1.0, self.accent_color, 2)

        # Draw door status indicator
        door_status = "DOOR OPEN" if door_open else "DOOR CLOSED"
        door_color = self.door_open_color if door_open else self.door_closed_color

        # Draw status pill at top right
        status_text_size = cv2.getTextSize(door_status, self.font, 0.7, 2)[0]
        pill_padding = 10
        pill_x = width - status_text_size[0] - pill_padding * 2 - 20
        pill_y = 15
        pill_width = status_text_size[0] + pill_padding * 2
        pill_height = status_text_size[1] + pill_padding * 2

        # Draw pill background
        cv2.rectangle(display_frame,
                      (pill_x, pill_y),
                      (pill_x + pill_width, pill_y + pill_height),
                      door_color, -1, cv2.LINE_AA)

        # Draw status text
        cv2.putText(display_frame, door_status,
                    (pill_x + pill_padding, pill_y + pill_height - pill_padding),
                    self.font, 0.7, (0, 0, 0), 2)

        # Draw system time at top left
        current_time = time.strftime("%H:%M:%S")
        cv2.putText(display_frame, current_time, (20, header_height // 2 + 10),
                    self.font, 0.7, self.text_color, 2)

        # Add to detection buffer for stability calculation
        if name is not None:
            self.detection_buffer.append(name)
        else:
            self.detection_buffer.append(None)

        # Draw name in center and bottom when face is detected
        if name is not None:
            conf_percent = int(confidence * 100)

            # Center display - large name
            center_text = f"{name}"
            center_text_size = cv2.getTextSize(center_text, self.font, 1.5, 3)[0]

            # Create text background with rounded corners
            text_bg_x = (width - center_text_size[0] - 40) // 2
            text_bg_y = (height + self.box_height // 2) // 2 - 20
            text_bg_width = center_text_size[0] + 40
            text_bg_height = center_text_size[1] + 20

            # Semi-transparent background
            text_bg = np.zeros((text_bg_height, text_bg_width, 3), dtype=np.uint8)
            text_bg[:] = status_color

            # Apply the text background to the frame with alpha blending
            alpha_text = 0.7
            roi = display_frame[text_bg_y:text_bg_y + text_bg_height, text_bg_x:text_bg_x + text_bg_width]
            cv2.addWeighted(text_bg, alpha_text, roi, 1 - alpha_text, 0, roi)

            # Draw text
            cv2.putText(display_frame, center_text,
                        (text_bg_x + 20, text_bg_y + center_text_size[1] + 10),
                        self.font, 1.5, (255, 255, 255), 3)

            # Bottom display
            bottom_text = f"Confidence: {conf_percent}%"
            bottom_text_size = cv2.getTextSize(bottom_text, self.font, 0.8, 2)[0]

            # Create info bar at bottom
            cv2.rectangle(display_frame,
                          (0, height - 50),
                          (width, height),
                          (30, 33, 39), -1)

            cv2.putText(display_frame, bottom_text,
                        ((width - bottom_text_size[0]) // 2, height - 20),
                        self.font, 0.8, status_color, 2)
        else:
            # Display "No Face Detected" when no face is found
            no_face_text = "Waiting for face..."
            no_face_size = cv2.getTextSize(no_face_text, self.font, 1.0, 2)[0]

            # Create info bar at bottom
            cv2.rectangle(display_frame,
                          (0, height - 50),
                          (width, height),
                          (30, 33, 39), -1)

            cv2.putText(display_frame, no_face_text,
                        ((width - no_face_size[0]) // 2, height - 20),
                        self.font, 1.0, self.accent_color, 2)

        # Draw frame
        cv2.rectangle(display_frame, (0, 0), (width - 1, height - 1), self.accent_color, 1)

        # Return the processed frame and box position
        return display_frame, (box_x, box_y, self.box_width, self.box_height)

    def is_stable_detection(self, current_name):
        """Check if the current detection has been stable for a certain number of frames"""
        if len(self.detection_buffer) < self.max_frames:
            return False

        # Count occurrences of the current name in the buffer
        name_count = sum(1 for name in self.detection_buffer if name == current_name)

        # Return True if the name appears in at least 70% of recent frames
        stability_threshold = int(self.max_frames * 0.7)
        return name_count >= stability_threshold