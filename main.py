# main.py
import time
import cv2
import os
import platform
import uuid
import threading
import numpy as np
import queue
from concurrent.futures import ThreadPoolExecutor

# Check system environment
IS_RASPBERRY_PI = platform.system() == "Linux" and platform.machine().startswith(("arm", "aarch"))
print(f"[INFO] Running on: {platform.system()} {platform.machine()}")
print(f"[INFO] Raspberry Pi detected: {IS_RASPBERRY_PI}")

# Import custom modules
from face_recognizer import SimpleFaceRecognizer
from door_controller import DoorController
from ui_helper import UIHelper
from api_service import create_api_service_from_config
from access_logger import AccessLogger, AccessLogType
from signalr_client import SignalRClient
import config


class FaceRecognitionDoorSystem:
    def __init__(self):
        # Initialize camera
        print("[INFO] Initializing camera...")
        self.camera = None
        self.init_camera()

        # Initialize face recognizer
        self.face_recognizer = SimpleFaceRecognizer(threshold=config.RECOGNITION_THRESHOLD)
        self.face_recognizer.load_employee_db(config.MODEL_PATH)

        # Initialize door controller
        self.door_controller = DoorController(
            pin_a1a=config.MOTOR_PIN_A1A,
            pin_a2b=config.MOTOR_PIN_A2B
        )

        # Initialize UI helper
        self.ui_helper = UIHelper()
        self.ui_helper.max_frames = config.MAX_STABLE_FRAMES

        # Initialize API service if enabled
        self.api_service = None
        if hasattr(config, 'ENABLE_API_VERIFICATION') and config.ENABLE_API_VERIFICATION:
            self.api_service = create_api_service_from_config(config)
            print(f"[INFO] API service initialized with URL: {config.API_BASE_URL}")
        else:
            print("[INFO] API verification is disabled")

        # Initialize access logger
        self.access_logger = AccessLogger(
            api_service=self.api_service,
            log_to_api=getattr(config, 'LOG_ACCESS_TO_API', False)
        )

        # Set up employee information cache
        self.recognized_employee_info = {}
        self.api_lock = threading.Lock()

        # Set up API request queue and thread pool for async processing
        self.api_request_queue = queue.Queue()
        self.api_thread_pool = ThreadPoolExecutor(max_workers=2)
        self.api_worker_thread = threading.Thread(target=self.api_worker, daemon=True)
        self.api_worker_thread.start()

        # Set up frame processing variables
        self.current_processing_id = None
        self.last_api_call_time = 0
        self.api_throttle_interval = 0.5  # seconds between API calls

        # Initialize SignalR client for model updates
        if hasattr(config, 'ENABLE_MODEL_AUTO_UPDATE') and config.ENABLE_MODEL_AUTO_UPDATE:
            self.signalr_client = SignalRClient()
            self.signalr_client.start(model_update_callback=self.on_model_update)
            print("[INFO] SignalR client started for model updates")
        else:
            self.signalr_client = None
            print("[INFO] Model auto-update is disabled")

        print("[INFO] Face recognition system initialized")

    def init_camera(self):
        try:
            if IS_RASPBERRY_PI:
                try:
                    # Try to use picamera2 on Raspberry Pi
                    from picamera2 import Picamera2
                    self.picam2 = Picamera2()
                    camera_config = self.picam2.create_preview_configuration(
                        main={"size": (config.CAMERA_WIDTH, config.CAMERA_HEIGHT)}
                    )
                    self.picam2.configure(camera_config)
                    self.picam2.start()
                    self.camera = None  # We'll use picam2 directly
                    print(f"[INFO] PiCamera2 ready ({config.CAMERA_WIDTH}x{config.CAMERA_HEIGHT})")
                    return  # Successfully initialized picamera2
                except ImportError as e:
                    print(f"[WARNING] Could not import picamera2: {e}")
                    print("[INFO] Falling back to OpenCV camera access")

                # Try using libcamera-based gstreamer pipeline if picamera2 fails
                try:
                    gst_pipeline = (
                        "libcamerasrc ! video/x-raw, width=640, height=480 ! "
                        "videoconvert ! appsink"
                    )
                    self.camera = cv2.VideoCapture(gst_pipeline, cv2.CAP_GSTREAMER)
                    if self.camera.isOpened():
                        print("[INFO] Successfully opened camera with GStreamer pipeline")
                        return
                    else:
                        print("[WARNING] Failed to open camera with GStreamer pipeline")
                except Exception as e:
                    print(f"[WARNING] GStreamer pipeline failed: {e}")

            # Default fallback: regular OpenCV camera
            self.camera = cv2.VideoCapture(0)
            if self.camera.isOpened():
                self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
                self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
                self.camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                print(f"[INFO] OpenCV camera ready ({config.CAMERA_WIDTH}x{config.CAMERA_HEIGHT})")
            else:
                print("[ERROR] Failed to open camera with any method")
        except Exception as e:
            print(f"[ERROR] Error initializing camera: {e}")
            print("[INFO] Using dummy camera.")

    def on_model_update(self, model_path):
        """Callback khi model được cập nhật từ SignalR"""
        try:
            print(f"[INFO] Received model update notification: {model_path}")

            # Reload model
            if os.path.exists(model_path):
                success = self.face_recognizer.load_employee_db(model_path)
                if success:
                    print(f"[INFO] Model successfully updated to: {model_path}")

                    # Cập nhật MODEL_PATH trong config nếu cần
                    # config.MODEL_PATH = model_path
                else:
                    print(f"[ERROR] Failed to load updated model from: {model_path}")
            else:
                print(f"[ERROR] Model file not found at: {model_path}")
        except Exception as e:
            print(f"[ERROR] Error handling model update: {e}")

    def api_worker(self):
        """Background worker thread to process API requests"""
        while True:
            try:
                # Get request from queue
                request = self.api_request_queue.get()
                if request is None:
                    break

                employee_id = request

                # Check cache first
                with self.api_lock:
                    cache_entry = self.recognized_employee_info.get(employee_id)
                    # Return if we have a fresh cache entry (less than 30 seconds old)
                    if cache_entry and (time.time() - cache_entry.get('last_verified', 0)) < 30:
                        self.api_request_queue.task_done()
                        continue

                # Make actual API call
                try:
                    print(f"[INFO] Making API call to verify employee ID: {employee_id}")
                    response = self.api_service.fetch_employee_by_id(employee_id)

                    if response.success and response.data:
                        # Extract data from the response according to the new structure
                        employee_name = response.data.employeeName

                        # Get status from enum - assuming EmployeeStatus.Active = 1
                        is_active = response.data.Status == 1
                        status_str = "Active" if is_active else "Inactive"

                        # Update cache
                        with self.api_lock:
                            self.recognized_employee_info[employee_id] = {
                                'employee_name': employee_name,
                                'is_authorized': is_active,
                                'last_verified': time.time(),
                                'api_message': f"API: {status_str}"
                            }

                        print(f"[INFO] API result: {status_str}, Name: {employee_name}")
                    else:
                        error_message = response.message or "Employee information not found"
                        print(f"[WARNING] API did not return valid data: {error_message}")

                        # Add to cache to prevent repeated failed calls
                        with self.api_lock:
                            self.recognized_employee_info[employee_id] = {
                                'employee_name': "",  # Don't display anything if verification fails
                                'is_authorized': False,
                                'last_verified': time.time(),
                                'api_message': error_message
                            }
                except Exception as e:
                    error_msg = f"API Error: {str(e)}"
                    print(f"[ERROR] {error_msg}")

                    # Add to cache to prevent repeated failed calls
                    with self.api_lock:
                        self.recognized_employee_info[employee_id] = {
                            'employee_name': "",  # Don't display anything if verification fails
                            'is_authorized': False,
                            'last_verified': time.time(),
                            'api_message': error_msg
                        }

                self.api_request_queue.task_done()
            except Exception as e:
                print(f"[ERROR] Error in API worker thread: {e}")
                if self.api_request_queue.qsize() > 0:
                    self.api_request_queue.task_done()

    def get_employee_info_from_cache(self, employee_id):
        """Get employee information from cache"""
        with self.api_lock:
            if employee_id in self.recognized_employee_info:
                info = self.recognized_employee_info[employee_id]
                return (
                    info.get('is_authorized', False),
                    info.get('employee_name', ""),  # Return empty string if not found
                    info.get('api_message', "From cache")
                )
            return False, "Verifying...", "Pending verification"  # Default values

    def request_employee_verification(self, employee_id):
        """Queue an employee verification request for async processing"""
        current_time = time.time()

        # Check if we need to throttle API calls
        if current_time - self.last_api_call_time < self.api_throttle_interval:
            return

        self.last_api_call_time = current_time

        # Add to queue for processing
        try:
            self.api_request_queue.put(employee_id)
        except Exception as e:
            print(f"[ERROR] Error adding to API queue: {e}")

    def process_frame(self, frame):
        # Create UI interface and get detection box position
        processed_frame, (box_x, box_y, box_width, box_height) = self.ui_helper.draw_ui(
            frame,
            self.door_controller.is_door_open()
        )

        # Extract face region from frame
        face_region = frame[box_y:box_y + box_height, box_x:box_x + box_width]

        if face_region.size > 0:  # Ensure valid crop region
            employee_id, confidence = self.face_recognizer.recognize(face_region)

            if employee_id is not None:
                # Queue API verification - this is non-blocking
                self.request_employee_verification(employee_id)

                # Get from cache (will be populated by async worker thread)
                is_authorized, employee_name, api_message = self.get_employee_info_from_cache(employee_id)

                # Display name or verification status message
                display_name = employee_name if employee_name else "Verifying..."

                # Update UI with recognition results
                processed_frame, _ = self.ui_helper.draw_ui(
                    frame,
                    self.door_controller.is_door_open(),
                    name=display_name,
                    confidence=confidence
                )

                # Check if authorized and detection is stable
                if is_authorized and self.ui_helper.is_stable_detection(employee_id):
                    # Check conditions to open door
                    current_time = time.time()
                    last_open_time = self.door_controller.get_last_open_time()

                    if not self.door_controller.is_door_open() and (
                            current_time - last_open_time) >= config.MIN_OPEN_INTERVAL:
                        self.door_controller.open_door()
                        # Log successful access
                        self.access_logger.log_access(
                            employee_id=employee_id,
                            employee_name=employee_name,
                            log_type=AccessLogType.ENTRY,
                            success=True,
                            message=api_message,
                            async_log=True  # Use async logging
                        )
                    elif self.door_controller.is_door_open() and (
                            current_time - last_open_time) >= config.DOOR_OPEN_DURATION:
                        self.door_controller.close_door()
                elif self.ui_helper.is_stable_detection(employee_id) and not is_authorized:
                    # Log denied access
                    self.access_logger.log_access(
                        employee_id=employee_id,
                        employee_name=employee_name if employee_name else f"Unknown {employee_id}",
                        log_type=AccessLogType.DENIED,
                        success=False,
                        message=f"Access denied: {api_message}",
                        async_log=True  # Use async logging
                    )
                    # Display access denied message
                    cv2.putText(processed_frame, "ACCESS DENIED",
                                (int(frame.shape[1] / 2) - 150, 30),
                                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
            else:
                # Update UI when no recognition
                processed_frame, _ = self.ui_helper.draw_ui(
                    frame,
                    self.door_controller.is_door_open(),
                    name=None
                )

        return processed_frame

    def run(self):
        """Run the face recognition system"""
        try:
            print("[INFO] Starting face recognition system...")
            frame_counter = 0
            last_fps_check = time.time()
            frames_count = 0

            # Prepare a dummy frame if camera doesn't work
            dummy_frame = None

            # Set up fullscreen window if SHOW_WINDOW = True
            if config.SHOW_WINDOW or not IS_RASPBERRY_PI:
                # Create a named window
                cv2.namedWindow('Camera Face Recognition', cv2.WINDOW_NORMAL)

                # Set window to windowed fullscreen
                cv2.setWindowProperty('Camera Face Recognition', cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
                print(f"[INFO] Display window set to fullscreen")

            while True:
                # Get frame from camera (or create dummy frame)
                if hasattr(self, 'picam2'):
                    frame = self.picam2.capture_array()
                    # Convert from BGR to RGB if needed
                    frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    ret = True
                elif self.camera is not None and self.camera.isOpened():
                    # Use OpenCV camera
                    ret, frame = self.camera.read()
                    if not ret:
                        print("[WARNING] Cannot read frame from camera.")
                        if dummy_frame is None:
                            # Create dummy frame
                            dummy_frame = np.zeros((config.CAMERA_HEIGHT, config.CAMERA_WIDTH, 3), dtype=np.uint8)
                            cv2.putText(dummy_frame, "Camera not working", (50, config.CAMERA_HEIGHT // 2),
                                        cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                        frame = dummy_frame
                else:
                    if dummy_frame is None:
                        # Create dummy frame
                        dummy_frame = np.zeros((config.CAMERA_HEIGHT, config.CAMERA_WIDTH, 3), dtype=np.uint8)
                        cv2.putText(dummy_frame, "Camera not working", (50, config.CAMERA_HEIGHT // 2),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                    frame = dummy_frame

                # Process frame and display results
                processed_frame = self.process_frame(frame)

                # Calculate FPS
                frames_count += 1
                if time.time() - last_fps_check >= 1.0:
                    fps = frames_count / (time.time() - last_fps_check)
                    # Add FPS to frame
                    cv2.putText(processed_frame, f"FPS: {fps:.2f}", (10, 70),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                    frames_count = 0
                    last_fps_check = time.time()

                # Display frame if SHOW_WINDOW = True or not on Raspberry Pi
                if config.SHOW_WINDOW or not IS_RASPBERRY_PI:
                    cv2.imshow('Camera Face Recognition', processed_frame)

                    # Exit on 'q' key press or ESC
                    key = cv2.waitKey(1) & 0xFF
                    if key == ord('q') or key == 27:  # q or ESC
                        break
                    # Toggle fullscreen on F11
                    elif key == ord('f'):
                        current_prop = cv2.getWindowProperty('Camera Face Recognition', cv2.WND_PROP_FULLSCREEN)
                        cv2.setWindowProperty('Camera Face Recognition', cv2.WND_PROP_FULLSCREEN,
                                              1.0 - current_prop)  # Toggle between 0 and 1
                else:
                    # Log for Raspberry Pi when not showing window
                    frame_counter += 1
                    if frame_counter % 30 == 0:  # Log every 30 frames
                        print("[INFO] System running (no GUI display)")

                # Small delay to reduce CPU load
                time.sleep(0.01)

        except KeyboardInterrupt:
            print("[INFO] System stopped by user")
        except Exception as e:
            print(f"[ERROR] Unexpected error: {e}")
        finally:
            self.cleanup()

    def cleanup(self):
        """Clean up resources when finished"""
        # Release camera
        if self.camera is not None and self.camera.isOpened():
            self.camera.release()

        cv2.destroyAllWindows()

        # Clean up GPIO resources
        self.door_controller.cleanup()

        # Stop API worker thread
        try:
            self.api_request_queue.put(None)  # Signal to stop
            self.api_thread_pool.shutdown(wait=False)
        except:
            pass

        # Stop SignalR client
        try:
            if hasattr(self, 'signalr_client') and self.signalr_client:
                self.signalr_client.stop()
                print("[INFO] SignalR client stopped")
        except Exception as e:
            print(f"[WARNING] Error stopping SignalR client: {e}")

        # Log system shutdown
        try:
            if hasattr(self, 'access_logger'):
                self.access_logger.log_access(
                    employee_id="SYSTEM",
                    employee_name="System Shutdown",
                    log_type=AccessLogType.EXIT,
                    success=True,
                    message="System stopped normally",
                    async_log=False  # Ensure log is written before exit
                )
        except Exception as e:
            print(f"[WARNING] Could not write shutdown log: {e}")

        print("[INFO] System stopped and resources cleaned up")


if __name__ == "__main__":
    # Initialize and run the system
    try:
        door_system = FaceRecognitionDoorSystem()

        # Log system startup
        try:
            if hasattr(door_system, 'access_logger'):
                door_system.access_logger.log_access(
                    employee_id="SYSTEM",
                    employee_name="System Startup",
                    log_type=AccessLogType.ENTRY,
                    success=True,
                    message=f"System started on {platform.system()} {platform.machine()}",
                    async_log=False
                )
        except Exception as e:
            print(f"[WARNING] Could not write startup log: {e}")

        # Run the system
        door_system.run()
    except Exception as e:
        print(f"[ERROR] Error starting system: {e}")

        # Log error if possible
        try:
            logger = AccessLogger()
            logger.log_access(
                employee_id="SYSTEM",
                employee_name="System Error",
                log_type=AccessLogType.ERROR,
                success=False,
                message=f"Startup error: {str(e)}",
                async_log=False
            )
        except Exception as log_error:
            print(f"[ERROR] Could not log error: {log_error}")