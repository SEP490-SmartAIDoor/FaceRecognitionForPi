# ui_helper.py
import cv2
import time
import collections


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

        # Timestamp for last UI update
        self.last_update_time = time.time()

    def draw_ui(self, frame, door_open=False, name=None, confidence=0):
        """Draw UI elements on the frame"""
        height, width = frame.shape[:2]

        # Calculate box position (centered)
        box_x = (width - self.box_width) // 2
        box_y = (height - self.box_height) // 2

        # Copy the frame to avoid modifying the original
        display_frame = frame.copy()

        # Select box color based on detection status
        if name is not None and confidence >= 0.7:
            box_color = self.box_color_success
        elif name is not None and confidence >= 0.5:
            box_color = self.box_color_warning
        else:
            box_color = self.box_color_default

        # Draw detection box
        cv2.rectangle(display_frame,
                      (box_x, box_y),
                      (box_x + self.box_width, box_y + self.box_height),
                      box_color, self.line_thickness)

        # Add status text
        status_text = []

        # Door status
        door_status = "Door opening" if door_open else "Door closing"
        status_text.append(door_status)

        # Recognition status
        if name is not None:
            conf_percent = int(confidence * 100)
            status_text.append(f"Face detected: {name} ({conf_percent}%)")
            # Add to detection buffer for stability calculation
            self.detection_buffer.append(name)
        else:
            status_text.append("Not detecting any face")
            # Add None to detection buffer
            self.detection_buffer.append(None)

        # Draw status text
        text_y = 30
        for text in status_text:
            # Draw background for text for better readability
            text_size = cv2.getTextSize(text, self.font, self.font_scale, self.text_thickness)[0]
            cv2.rectangle(display_frame,
                          (10, text_y - 20),
                          (10 + text_size[0], text_y + 5),
                          (0, 0, 0), -1)  # Black background

            # Draw text
            cv2.putText(display_frame, text, (10, text_y),
                        self.font, self.font_scale, self.text_color, self.text_thickness)
            text_y += 40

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