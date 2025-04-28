import atexit
import os
import platform
import queue
import signal
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

from button_controller import ButtonController
from rabbitmq_listener import RabbitMQListener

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
from config_loader import Config

class FaceRecognitionDoorSystem:
    def __init__(self):
        # Initialize cameras
        print("[INFO] Initializing cameras...")
        self.entry_camera = None
        self.exit_camera = None
        self.picam2_entry = None
        self.picam2_exit = None
        self.init_cameras()

        # Initialize face recognizer
        self.face_recognizer = SimpleFaceRecognizer(threshold=Config.RECOGNITION_THRESHOLD)

        # Load model theo đường dẫn trong config
        try:
            model_path = os.path.join(Config.MODELS_DIRECTORY, Config.MODEL_PATH)
            if os.path.exists(model_path):
                self.face_recognizer.load_employee_db(model_path)
                print(f"[INFO] Loaded model from: {model_path}")
            else:
                print(f"[WARNING] Model file not found at: {model_path}")
                # Tìm model mới nhất trong thư mục models nếu không tìm thấy model chỉ định
                self._load_latest_model()
        except Exception as e:
            print(f"[ERROR] Error loading model: {e}")
            self._load_latest_model()

        # Kiểm tra xem có file trigger báo hiệu model mới không
        trigger_dir = Config.MODELS_DIRECTORY if Config.MODELS_DIRECTORY else "."
        trigger_path = os.path.join(trigger_dir, "model_updated.trigger")

        if os.path.exists(trigger_path):
            try:
                # Đọc nội dung file trigger
                with open(trigger_path, 'r') as f:
                    trigger_content = f.read().strip()

                # Định dạng trong file trigger có thể là: model_filename,timestamp
                parts = trigger_content.split(',')
                if len(parts) >= 1:
                    model_filename = parts[0]
                    print(f"[INFO] Found model update trigger with model: {model_filename}")

                    # Tạo đường dẫn đầy đủ cho model
                    model_full_path = os.path.join(Config.MODELS_DIRECTORY, model_filename)

                    # Kiểm tra xem file model có tồn tại không
                    if os.path.exists(model_full_path):
                        # Tải model
                        if self.face_recognizer.load_employee_db(model_full_path):
                            print(f"[INFO] Successfully loaded model from trigger: {model_full_path}")
                            # Cập nhật MODEL_PATH trong config runtime
                            Config.MODEL_PATH = model_filename
                        else:
                            print(f"[WARNING] Failed to load model from trigger: {model_full_path}")

                # Xóa file trigger sau khi xử lý
                os.remove(trigger_path)
                print(f"[INFO] Removed model update trigger file after processing")

            except Exception as e:
                print(f"[WARNING] Error processing model update trigger: {e}")
                # Cố gắng xóa file trigger có vấn đề
                try:
                    os.remove(trigger_path)
                except:
                    pass

        # Initialize door controller
        self.door_controller = DoorController(
            pin_a1a=Config.MOTOR_PIN_A1A,
            pin_a2b=Config.MOTOR_PIN_A2B,
            open_duration=getattr(Config, 'DOOR_OPEN_DURATION', 10.0),  # Sử dụng từ config hoặc mặc định 10 giây
            motor_run_time=getattr(Config, 'MOTOR_RUN_TIME', 2.0)  # Thêm tham số mới, mặc định 2 giây
        )

        self.button_controller = ButtonController(
            button_pin=getattr(Config, 'BUTTON_PIN', 17),  # Lấy từ config hoặc dùng mặc định 17
            door_controller=self.door_controller
        )
        print("[INFO] Button controller initialized")

        # Initialize UI helper for entry and exit cameras
        self.entry_ui_helper = UIHelper(max_frames=Config.MAX_STABLE_FRAMES, camera_type="ENTRY")
        self.exit_ui_helper = UIHelper(max_frames=Config.MAX_STABLE_FRAMES, camera_type="EXIT")

        # Initialize API service if enabled
        self.api_service = None
        if hasattr(Config, 'ENABLE_API_VERIFICATION') and Config.ENABLE_API_VERIFICATION:
            self.api_service = create_api_service_from_config(Config)
            print(f"[INFO] API service initialized with URL: {Config.API_BASE_URL}")
        else:
            print("[INFO] API verification is disabled")

        # Initialize access logger
        self.access_logger = AccessLogger(
            api_service=self.api_service,
            log_to_api=getattr(Config, 'LOG_ACCESS_TO_API', False)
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
        # if hasattr(config, 'ENABLE_MODEL_AUTO_UPDATE') and Config.ENABLE_MODEL_AUTO_UPDATE:
        #    self.signalr_client = SignalRClient()
        #    self.signalr_client.start(model_update_callback=self.on_model_update)
        #    print("[INFO] SignalR client started for model updates")
        #else:
        #    self.signalr_client = None
        #    print("[INFO] Model auto-update is disabled")

        if getattr(Config, 'ENABLE_MODEL_AUTO_UPDATE', True):
            exchange_name = "model.deployment.exchange"  # Exchange mà publisher sử dụng
            exchange_type = "fanout"  # Có thể đổi thành "topic" nếu cần routing key
            self.rabbitmq_listener = RabbitMQListener(exchange_name, exchange_type, self.on_model_update)
            self.rabbitmq_listener.start()
            print("[INFO] RabbitMQ listener started for model updates")
        else:
            self.rabbitmq_listener = None
            print("[INFO] Model auto-update is disabled")

        print("[INFO] Face recognition system initialized")

    def init_cameras(self):
        """Initialize entry and exit cameras"""
        try:
            if IS_RASPBERRY_PI:
                try:
                    # Try to use libcamera for Raspberry Pi
                    from picamera2 import Picamera2
                    # Initialize the first camera (entry)
                    self.picam2_entry = Picamera2(0)  # Camera/Disp 1 for entry
                    camera_config = self.picam2_entry.create_preview_configuration(
                        main={"size": (Config.CAMERA_WIDTH, Config.CAMERA_HEIGHT)})
                    self.picam2_entry.configure(camera_config)
                    self.picam2_entry.start()
                    print("[INFO] Entry camera initialized using libcamera")

                    # Initialize the second camera (exit) if DUAL_CAMERA_MODE is enabled
                    if hasattr(Config, 'DUAL_CAMERA_MODE') and Config.DUAL_CAMERA_MODE:
                        try:
                            self.picam2_exit = Picamera2(1)  # Camera/Disp 2 for exit
                            camera_config = self.picam2_exit.create_preview_configuration(
                                main={"size": (Config.CAMERA_WIDTH, Config.CAMERA_HEIGHT)})
                            self.picam2_exit.configure(camera_config)
                            self.picam2_exit.start()
                            print("[INFO] Exit camera initialized using libcamera")
                        except Exception as e:
                            print(f"[WARNING] Could not initialize exit camera: {e}")
                            self.picam2_exit = None
                except Exception as e:
                    print(f"[WARNING] Could not initialize picamera2, falling back to OpenCV: {e}")
                    # Fall back to OpenCV
                    self.entry_camera = cv2.VideoCapture(0)
                    if self.entry_camera.isOpened():
                        self.entry_camera.set(cv2.CAP_PROP_FRAME_WIDTH, Config.CAMERA_WIDTH)
                        self.entry_camera.set(cv2.CAP_PROP_FRAME_HEIGHT, Config.CAMERA_HEIGHT)
                        print("[INFO] Entry camera initialized using OpenCV")

                    # Initialize exit camera if DUAL_CAMERA_MODE is enabled
                    if hasattr(Config, 'DUAL_CAMERA_MODE') and Config.DUAL_CAMERA_MODE:
                        try:
                            self.exit_camera = cv2.VideoCapture(1)
                            if self.exit_camera.isOpened():
                                self.exit_camera.set(cv2.CAP_PROP_FRAME_WIDTH, Config.CAMERA_WIDTH)
                                self.exit_camera.set(cv2.CAP_PROP_FRAME_HEIGHT, Config.CAMERA_HEIGHT)
                                print("[INFO] Exit camera initialized using OpenCV")
                            else:
                                print("[WARNING] Exit camera could not be opened")
                                self.exit_camera = None
                        except Exception as e:
                            print(f"[WARNING] Could not initialize exit camera: {e}")
                            self.exit_camera = None
            else:
                # Regular OpenCV camera for non-Pi platforms
                self.entry_camera = cv2.VideoCapture(0)
                if self.entry_camera.isOpened():
                    self.entry_camera.set(cv2.CAP_PROP_FRAME_WIDTH, Config.CAMERA_WIDTH)
                    self.entry_camera.set(cv2.CAP_PROP_FRAME_HEIGHT, Config.CAMERA_HEIGHT)
                    print("[INFO] Entry camera initialized using OpenCV")
                else:
                    print("[WARNING] Entry camera could not be opened")
                    self.entry_camera = None

                # Initialize exit camera if DUAL_CAMERA_MODE is enabled
                if hasattr(Config, 'DUAL_CAMERA_MODE') and Config.DUAL_CAMERA_MODE:
                    try:
                        self.exit_camera = cv2.VideoCapture(1)
                        if self.exit_camera.isOpened():
                            self.exit_camera.set(cv2.CAP_PROP_FRAME_WIDTH, Config.CAMERA_WIDTH)
                            self.exit_camera.set(cv2.CAP_PROP_FRAME_HEIGHT, Config.CAMERA_HEIGHT)
                            print("[INFO] Exit camera initialized using OpenCV")
                        else:
                            print("[WARNING] Exit camera could not be opened")
                            self.exit_camera = None
                    except Exception as e:
                        print(f"[WARNING] Could not initialize exit camera: {e}")
                        self.exit_camera = None
        except Exception as e:
            print(f"[ERROR] Failed to initialize cameras: {e}")
            self.entry_camera = None
            self.exit_camera = None

    def _load_latest_model(self):
        """
        Tìm và tải model mới nhất trong thư mục models.
        Ưu tiên tải model được chỉ định trong Config.MODEL_PATH trước,
        nếu không tìm thấy sẽ tải model mới nhất theo thời gian sửa đổi.

        Returns:
            bool: True nếu tải thành công, False nếu thất bại
        """
        try:
            # Đảm bảo thư mục models tồn tại
            if not os.path.exists(Config.MODELS_DIRECTORY):
                os.makedirs(Config.MODELS_DIRECTORY)
                print(f"[INFO] Created models directory: {Config.MODELS_DIRECTORY}")
                return False

            # Ưu tiên tải model từ MODEL_PATH trong config
            if Config.MODEL_PATH:
                # Tạo đường dẫn đầy đủ cho model
                model_full_path = os.path.join(Config.MODELS_DIRECTORY, Config.MODEL_PATH)

                # Kiểm tra xem file model có tồn tại không
                if os.path.exists(model_full_path):
                    # Tải model
                    success = self.face_recognizer.load_employee_db(model_full_path)
                    if success:
                        print(f"[INFO] Successfully loaded model from Config.MODEL_PATH: {model_full_path}")
                        return True
                    else:
                        print(f"[WARNING] Failed to load model from Config.MODEL_PATH: {model_full_path}")
                else:
                    print(f"[WARNING] Model specified in Config.MODEL_PATH not found: {model_full_path}")

            # Nếu không tìm thấy hoặc không tải được model từ MODEL_PATH,
            # tìm model mới nhất theo thời gian sửa đổi
            print("[INFO] Searching for the latest model by modification time...")
            model_files = [f for f in os.listdir(Config.MODELS_DIRECTORY) if f.endswith('_model.pkl')]

            if not model_files:
                print("[WARNING] No model files found in models directory")
                return False

            # Sắp xếp theo thời gian sửa đổi gần nhất
            model_files.sort(key=lambda x: os.path.getmtime(os.path.join(Config.MODELS_DIRECTORY, x)), reverse=True)

            # Lấy file mới nhất
            latest_model = model_files[0]
            model_path = os.path.join(Config.MODELS_DIRECTORY, latest_model)

            # Tải model
            success = self.face_recognizer.load_employee_db(model_path)
            if success:
                print(f"[INFO] Loaded latest model by modification time: {model_path}")
                # Cập nhật cấu hình runtime (nhưng không ghi vào file Config.py)
                Config.MODEL_PATH = latest_model
                print(f"[INFO] Updated runtime Config.MODEL_PATH to: {latest_model}")
                return True
            else:
                print(f"[ERROR] Failed to load latest model: {model_path}")
                return False

        except Exception as e:
            print(f"[ERROR] Error loading latest model: {e}")
            return False

    def on_model_update(self, model_path):
        """
        Callback để cập nhật model khi nhận được thông báo deploy từ RabbitMQ.
        Nếu file model không tồn tại, sẽ fetch model từ API.
        Sau khi load model thành công, cập nhật MODEL_PATH vào file config.json.
        """
        try:
            print(f"[INFO] Received model update notification: {model_path}")

            # Nếu file model không tồn tại, gọi API để tải model về
            if not os.path.exists(model_path):
                print(f"[INFO] Model file not found locally, attempting to download from API.")

                # Giả sử model_path có định dạng: <models_directory>/<model_id>_model.pkl
                model_file = os.path.basename(model_path)
                # Lấy model_id từ tên file, ví dụ: "abc123_model.pkl" => model_id = "abc123"
                model_id = model_file.replace("_model.pkl", "")

                # Kiểm tra xem API service đã được khởi tạo hay chưa
                if self.api_service:
                    success, downloaded_path, message = self.api_service.download_model(model_id)
                    if success:
                        model_path = downloaded_path
                        print(f"[INFO] Model downloaded successfully: {model_path}")
                    else:
                        print(f"[ERROR] Failed to download model: {message}")
                        return False
                else:
                    print(f"[ERROR] API service is not initialized, cannot download model.")
                    return False

            # Sau khi đảm bảo file model tồn tại, tải model mới qua face recognizer
            success = self.face_recognizer.load_employee_db(model_path)
            if success:
                print(f"[INFO] Model updated successfully: {model_path}")
                # Cập nhật tên file model trong runtime config
                new_model_path = os.path.basename(model_path)
                Config.MODEL_PATH = new_model_path
                print(f"[INFO] Updated runtime Config.MODEL_PATH to: {Config.MODEL_PATH}")

                # Cập nhật MODEL_PATH vào file config.json
                from config_loader import update_model_path  # Import hàm update_model_path
                update_model_path(new_model_path)

                return True
            else:
                print(f"[ERROR] Failed to load model from: {model_path}")
                return False

        except Exception as e:
            print(f"[ERROR] Error in model update callback: {e}")
            return False

    def api_worker(self):
        """Background worker thread to process API requests"""
        while True:
            try:
                # Get request from queue
                request = self.api_request_queue.get()
                if request is None:
                    break

                employee_id, access_type = request

                # Check cache first
                with self.api_lock:
                    cache_key = f"{employee_id}_{access_type}"
                    cache_entry = self.recognized_employee_info.get(cache_key)
                    # Return if we have a fresh cache entry (less than 30 seconds old)
                    if cache_entry and (time.time() - cache_entry.get('last_verified', 0)) < 30:
                        self.api_request_queue.task_done()
                        continue

                # Make actual API call
                try:
                    print(f"[INFO] Making API call to verify employee ID: {employee_id} for {access_type}")

                    # Create a request object for the API
                    access_request = {
                        "employeeId": employee_id,
                        "gateId": Config.GATE_ID,
                        "accessType": access_type
                    }

                    # Call the check-access API endpoint
                    response = self.api_service.check_employee_access(access_request)

                    if response.success and response.data:
                        # Extract data from the response
                        employee_name = response.data.get('employeeName', '')
                        has_access = response.data.get('hasAccessPermission', False)
                        access_denied_reason = response.data.get('accessDeniedReason', '')
                        status_str = "Authorized" if has_access else "Denied"

                        # Handle Unicode for Vietnamese characters
                        if employee_name:
                            try:
                                # Try to ensure name is in a safe encoding for OpenCV
                                employee_name = employee_name.encode('latin-1', 'replace').decode('latin-1')
                            except:
                                # If that fails, remove any non-ASCII characters
                                employee_name = ''.join(c for c in employee_name if ord(c) < 128)

                        if access_denied_reason:
                            try:
                                # Try to convert Vietnamese to ASCII equivalents
                                access_denied_reason = access_denied_reason.encode('latin-1', 'replace').decode(
                                    'latin-1')
                            except:
                                # If that fails, remove any non-ASCII characters
                                access_denied_reason = ''.join(c for c in access_denied_reason if ord(c) < 128)

                        # Update cache
                        with self.api_lock:
                            self.recognized_employee_info[cache_key] = {
                                'employee_name': employee_name,
                                'is_authorized': has_access,
                                'last_verified': time.time(),
                                'api_message': f"API: {status_str}",
                                'access_denied_reason': access_denied_reason if not has_access else ""
                            }

                        print(f"[INFO] API result: {status_str}, Name: {employee_name}")
                        if not has_access:
                            print(f"[INFO] Access denied reason: {access_denied_reason}")
                    else:
                        # Extract message from response
                        error_message = response.message or "Employee information not found"

                        # Handle Unicode for message
                        try:
                            error_message = error_message.encode('latin-1', 'replace').decode('latin-1')
                        except:
                            error_message = ''.join(c for c in error_message if ord(c) < 128)

                        print(f"[WARNING] API did not return valid data: {error_message}")

                        # Add to cache to prevent repeated failed calls
                        with self.api_lock:
                            self.recognized_employee_info[cache_key] = {
                                'employee_name': "",  # Don't display anything if verification fails
                                'is_authorized': False,
                                'last_verified': time.time(),
                                'api_message': error_message,
                                'access_denied_reason': error_message
                            }
                except Exception as e:
                    error_msg = f"API Error: {str(e)}"
                    print(f"[ERROR] {error_msg}")

                    # Add to cache to prevent repeated failed calls
                    with self.api_lock:
                        self.recognized_employee_info[cache_key] = {
                            'employee_name': "",  # Don't display anything if verification fails
                            'is_authorized': False,
                            'last_verified': time.time(),
                            'api_message': error_msg,
                            'access_denied_reason': error_msg
                        }

                self.api_request_queue.task_done()
            except Exception as e:
                print(f"[ERROR] Error in API worker thread: {e}")
                if self.api_request_queue.qsize() > 0:
                    self.api_request_queue.task_done()

    def get_employee_info_from_cache(self, employee_id, access_type):
        """
        Get employee information from cache

        Returns:
            tuple: (is_authorized, employee_name, api_message, access_denied_reason)
        """
        with self.api_lock:
            cache_key = f"{employee_id}_{access_type}"
            if cache_key in self.recognized_employee_info:
                info = self.recognized_employee_info[cache_key]
                return (
                    info.get('is_authorized', False),
                    info.get('employee_name', ""),
                    info.get('api_message', "From cache"),
                    info.get('access_denied_reason', "")
                )
            # Return default values if not in cache
            return False, "", "Verifying...", ""

    def request_employee_verification(self, employee_id, access_type):
        """Queue an employee verification request for async processing"""
        current_time = time.time()

        # Check if we need to throttle API calls
        if current_time - self.last_api_call_time < self.api_throttle_interval:
            return

        self.last_api_call_time = current_time

        # Add to queue for processing
        try:
            self.api_request_queue.put((employee_id, access_type))
        except Exception as e:
            print(f"[ERROR] Error adding to API queue: {e}")

    def process_entry_frame(self, frame):
        """Process frame from entry camera"""
        # Create UI interface and get detection box position
        processed_frame, (box_x, box_y, box_width, box_height) = self.entry_ui_helper.draw_ui(
            frame,
            self.door_controller.is_door_open()
        )

        # Extract face region from frame
        if frame is not None and box_y + box_height <= frame.shape[0] and box_x + box_width <= frame.shape[1]:
            face_region = frame[box_y:box_y + box_height, box_x:box_x + box_width]

            if face_region.size > 0:  # Ensure valid crop region
                employee_id, confidence = self.face_recognizer.recognize(face_region)

                if employee_id is not None:
                    # Queue API verification for ENTRY - this is non-blocking
                    self.request_employee_verification(employee_id, "ENTRY")

                    # Get from cache (will be populated by async worker thread)
                    is_authorized, employee_name, api_message, access_denied_reason = self.get_employee_info_from_cache(
                        employee_id, "ENTRY")

                    # Determine access status for UI display
                    access_status = "AUTHORIZED" if is_authorized else "DENIED" if access_denied_reason else "VERIFYING"

                    # Choose appropriate status message
                    status_message = ""
                    if access_status == "AUTHORIZED":
                        status_message = "Employee has access permission"
                    elif access_status == "DENIED":
                        # Use the specific reason from API if available
                        status_message = access_denied_reason if access_denied_reason else "Access denied"
                    else:
                        status_message = "Verifying access permission..."

                    # Display name or verification status message
                    display_name = employee_name if employee_name else f"ID:{employee_id}"

                    # Update UI with recognition results
                    processed_frame, _ = self.entry_ui_helper.draw_ui(
                        frame,
                        self.door_controller.is_door_open(),
                        name=display_name,
                        confidence=confidence,
                        access_status=access_status,
                        status_message=status_message
                    )

                    if is_authorized:
                        # Check conditions to open door
                        current_time = time.time()
                        last_open_time = self.door_controller.get_last_open_time()
                        door_is_open = self.door_controller.is_door_open()
                        door_in_transition = self.door_controller.is_door_in_transition()
                        min_interval_ok = (current_time - last_open_time) >= Config.MIN_OPEN_INTERVAL

                        print(f"[DEBUG] Door status - Open: {door_is_open}, In transition: {door_in_transition}")
                        print(
                            f"[DEBUG] Last opened: {current_time - last_open_time:.1f}s ago, Min interval: {Config.MIN_OPEN_INTERVAL}s")

                        # Chỉ mở cửa nếu:
                        # 1. Cửa không ở trạng thái mở
                        # 2. Cửa không đang trong quá trình chuyển tiếp (mở hoặc đóng)
                        # 3. Đã qua đủ thời gian giữa các lần mở
                        if not door_is_open and not door_in_transition and min_interval_ok:
                            print(f"[INFO] Opening door for authorized employee: {employee_id} - {employee_name}")

                            # Mở cửa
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
                        else:
                            # Ghi log chi tiết về lý do không mở cửa
                            if door_is_open:
                                print(
                                    f"[INFO] Door already open, not opening again for: {employee_id} - {employee_name}")
                            elif door_in_transition:
                                print(f"[INFO] Door is in transition state, cannot open/close now")
                            elif not min_interval_ok:
                                time_since_last = current_time - last_open_time
                                time_to_wait = Config.MIN_OPEN_INTERVAL - time_since_last
                                print(f"[INFO] Must wait {time_to_wait:.1f}s more before opening door again")
                    elif not is_authorized and access_denied_reason:
                        # Log denied access
                        self.access_logger.log_access(
                            employee_id=employee_id,
                            employee_name=employee_name if employee_name else f"Unknown {employee_id}",
                            log_type=AccessLogType.DENIED,
                            success=False,
                            message=f"Entry denied: {access_denied_reason if access_denied_reason else api_message}",
                            async_log=True  # Use async logging
                        )
                else:
                    # Update UI when no recognition
                    processed_frame, _ = self.entry_ui_helper.draw_ui(
                        frame,
                        self.door_controller.is_door_open(),
                        name=None
                    )

        return processed_frame

    def process_exit_frame(self, frame):
        """Process frame from exit camera"""
        if frame is None:
            # Return a blank frame if the input is None
            blank_frame = np.zeros((Config.CAMERA_HEIGHT, Config.CAMERA_WIDTH, 3), dtype=np.uint8)
            return self.exit_ui_helper.draw_ui(blank_frame, self.door_controller.is_door_open())[0]

        # Create UI interface and get detection box position
        processed_frame, (box_x, box_y, box_width, box_height) = self.exit_ui_helper.draw_ui(
            frame,
            self.door_controller.is_door_open()
        )

        # Extract face region from frame
        if box_y + box_height <= frame.shape[0] and box_x + box_width <= frame.shape[1]:
            face_region = frame[box_y:box_y + box_height, box_x:box_x + box_width]

            if face_region.size > 0:  # Ensure valid crop region
                employee_id, confidence = self.face_recognizer.recognize(face_region)

                if employee_id is not None:
                    # Queue API verification for EXIT - this is non-blocking
                    self.request_employee_verification(employee_id, "EXIT")

                    # Get from cache (will be populated by async worker thread)
                    is_authorized, employee_name, api_message, access_denied_reason = self.get_employee_info_from_cache(
                        employee_id, "EXIT")

                    # Determine access status for UI display
                    access_status = "AUTHORIZED" if is_authorized else "DENIED" if access_denied_reason else "VERIFYING"

                    # Choose appropriate status message
                    status_message = ""
                    if access_status == "AUTHORIZED":
                        status_message = "Employee has exit permission"
                    elif access_status == "DENIED":
                        # Use the specific reason from API if available
                        status_message = access_denied_reason if access_denied_reason else "Exit denied"
                    else:
                        status_message = "Verifying exit permission..."

                    # Display name or verification status message
                    display_name = employee_name if employee_name else f"ID:{employee_id}"

                    # Update UI with recognition results
                    processed_frame, _ = self.exit_ui_helper.draw_ui(
                        frame,
                        self.door_controller.is_door_open(),
                        name=display_name,
                        confidence=confidence,
                        access_status=access_status,
                        status_message=status_message
                    )

                    # Check if authorized and detection is stable
                    if is_authorized:
                        # Check conditions to open door
                        current_time = time.time()
                        last_open_time = self.door_controller.get_last_open_time()

                        if not self.door_controller.is_door_open() and (
                                current_time - last_open_time) >= Config.MIN_OPEN_INTERVAL:
                            self.door_controller.open_door()
                            # Log successful exit
                            self.access_logger.log_access(
                                employee_id=employee_id,
                                employee_name=employee_name,
                                log_type=AccessLogType.EXIT,
                                success=True,
                                message=api_message,
                                async_log=True  # Use async logging
                            )
                        elif self.door_controller.is_door_open() and (
                                current_time - last_open_time) >= Config.DOOR_OPEN_DURATION:
                            self.door_controller.close_door()
                    elif not is_authorized and access_denied_reason:
                        # Log denied access
                        self.access_logger.log_access(
                            employee_id=employee_id,
                            employee_name=employee_name if employee_name else f"Unknown {employee_id}",
                            log_type=AccessLogType.DENIED,
                            success=False,
                            message=f"Exit denied: {access_denied_reason if access_denied_reason else api_message}",
                            async_log=True  # Use async logging
                        )
                else:
                    # Update UI when no recognition
                    processed_frame, _ = self.exit_ui_helper.draw_ui(
                        frame,
                        self.door_controller.is_door_open(),
                        name=None
                    )

        return processed_frame

    def get_camera_frame(self, camera_type):
        """Get frame from specified camera type (entry or exit)"""
        try:
            if camera_type == 'entry':
                if hasattr(self, 'picam2_entry') and self.picam2_entry is not None:
                    # Get frame from picamera2 for entry
                    frame = self.picam2_entry.capture_array()
                    # Convert from BGR to RGB if needed
                    frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    return frame
                elif hasattr(self, 'entry_camera') and self.entry_camera is not None and self.entry_camera.isOpened():
                    # Get frame from OpenCV camera for entry
                    ret, frame = self.entry_camera.read()
                    if ret:
                        return frame
            elif camera_type == 'exit':
                if hasattr(self, 'picam2_exit') and self.picam2_exit is not None:
                    # Get frame from picamera2 for exit
                    frame = self.picam2_exit.capture_array()
                    # Convert from BGR to RGB if needed
                    frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    return frame
                elif hasattr(self, 'exit_camera') and self.exit_camera is not None and self.exit_camera.isOpened():
                    # Get frame from OpenCV camera for exit
                    ret, frame = self.exit_camera.read()
                    if ret:
                        return frame
            return None
        except Exception as e:
            print(f"[WARNING] Error getting {camera_type} camera frame: {e}")
            return None

    def run(self):
        """Run the face recognition system"""
        try:
            print("[INFO] Starting face recognition system...")

            # Cài đặt xử lý tín hiệu để đảm bảo cleanup được gọi khi Ctrl+C
            def signal_handler(sig, frame):
                print("\n[INFO] Shutdown signal received, cleaning up...")
                self.cleanup()
                sys.exit(0)

            # Đăng ký xử lý tín hiệu
            signal.signal(signal.SIGINT, signal_handler)
            signal.signal(signal.SIGTERM, signal_handler)

            # Bắt đầu vòng lặp chính
            frame_counter = 0
            last_fps_check = time.time()
            frames_count = 0
            frame_skip = 5
            # Prepare dummy frames if cameras don't work
            entry_dummy_frame = None
            exit_dummy_frame = None

            # Set up fullscreen window if SHOW_WINDOW = True
            if Config.SHOW_WINDOW or not IS_RASPBERRY_PI:
                # Create named windows
                cv2.namedWindow('Entry Camera', cv2.WINDOW_NORMAL)
                if (hasattr(self, 'exit_camera') and self.exit_camera is not None) or \
                        (hasattr(self, 'picam2_exit') and self.picam2_exit is not None):
                    cv2.namedWindow('Exit Camera', cv2.WINDOW_NORMAL)

                # Set window size (can be adjusted as needed)
                cv2.resizeWindow('Entry Camera', Config.CAMERA_WIDTH, Config.CAMERA_HEIGHT)
                if (hasattr(self, 'exit_camera') and self.exit_camera is not None) or \
                        (hasattr(self, 'picam2_exit') and self.picam2_exit is not None):
                    cv2.resizeWindow('Exit Camera', Config.CAMERA_WIDTH, Config.CAMERA_HEIGHT)

                print(f"[INFO] Display windows initialized")

            while True:
                # Get frame from entry camera (or create dummy frame)
                entry_frame = self.get_camera_frame('entry')
                if entry_frame is None:
                    # Handle no camera case
                    entry_frame = entry_dummy_frame
                    if entry_dummy_frame is None:
                        # Create dummy frame
                        entry_dummy_frame = np.zeros((Config.CAMERA_HEIGHT, Config.CAMERA_WIDTH, 3), dtype=np.uint8)
                        cv2.putText(entry_dummy_frame, "Entry Camera not working", (50, Config.CAMERA_HEIGHT // 2),
                                    cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                    entry_frame = entry_dummy_frame

                # Always draw basic UI first
                base_frame, _ = self.entry_ui_helper.draw_ui(entry_frame, self.door_controller.is_door_open())
                # Only process every Nth frame
                if frame_counter % frame_skip == 0:
                    processed_frame = self.process_entry_frame(base_frame)
                else:
                    processed_frame = base_frame

                frame_counter += 1

                # Get frame from exit camera if available
                exit_frame = None
                processed_exit_frame = None

                if (hasattr(self, 'exit_camera') and self.exit_camera is not None) or \
                        (hasattr(self, 'picam2_exit') and self.picam2_exit is not None):
                    exit_frame = self.get_camera_frame('exit')
                    if exit_frame is None:
                        if exit_dummy_frame is None:
                            # Create dummy frame
                            exit_dummy_frame = np.zeros((Config.CAMERA_HEIGHT, Config.CAMERA_WIDTH, 3), dtype=np.uint8)
                            cv2.putText(exit_dummy_frame, "Exit Camera not working", (50, Config.CAMERA_HEIGHT // 2),
                                        cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                        exit_frame = exit_dummy_frame

                    # Process exit frame
                    processed_exit_frame = self.process_exit_frame(exit_frame)

                # Calculate FPS
                frames_count += 1
                if time.time() - last_fps_check >= 1.0:
                    fps = frames_count / (time.time() - last_fps_check)
                    # Add FPS to frames
                    cv2.putText(processed_frame, f"FPS: {fps:.2f}", (10, 70),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                    if processed_exit_frame is not None:
                        cv2.putText(processed_exit_frame, f"FPS: {fps:.2f}", (10, 70),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                    frames_count = 0
                    last_fps_check = time.time()

                # Display frames if SHOW_WINDOW = True or not on Raspberry Pi
                if Config.SHOW_WINDOW or not IS_RASPBERRY_PI:
                    cv2.imshow('Entry Camera', processed_frame)
                    if processed_exit_frame is not None:
                        cv2.imshow('Exit Camera', processed_exit_frame)

                    # Exit on 'q' key press or ESC
                    key = cv2.waitKey(1) & 0xFF
                    if key == ord('q') or key == 27:  # q or ESC
                        break
                else:
                    # Log for Raspberry Pi when not showing window
                    frame_counter += 1
                    if frame_counter % 30 == 0:  # Log every 30 frames
                        print("[INFO] System running (no GUI display)")

                # Small delay to reduce CPU load
                time.sleep(0.01)

        except KeyboardInterrupt:
            print("\n[INFO] System stopped by user")
        except Exception as e:
            print(f"[ERROR] Unexpected error: {e}")
        finally:
            self.cleanup()

    def cleanup(self):
        """Clean up resources when finished"""
        print("[INFO] Starting system cleanup...")

        # Đảm bảo cửa đóng trước khi giải phóng tài nguyên
        if hasattr(self, 'door_controller'):
            print("[INFO] Ensuring door is closed before shutdown...")
            self.door_controller.cleanup()  # Phương thức này sẽ đóng cửa trước

        # Cleanup button controller
        if hasattr(self, 'button_controller'):
            try:
                self.button_controller.cleanup()
                print("[INFO] Button controller cleaned up")
            except Exception as e:
                print(f"[WARNING] Error cleaning up button controller: {e}")

        # Release cameras
        if hasattr(self, 'entry_camera') and self.entry_camera is not None:
            try:
                if self.entry_camera.isOpened():
                    self.entry_camera.release()
                    print("[INFO] Entry camera released")
            except Exception as e:
                print(f"[WARNING] Error releasing entry camera: {e}")

        if hasattr(self, 'exit_camera') and self.exit_camera is not None:
            try:
                if self.exit_camera.isOpened():
                    self.exit_camera.release()
                    print("[INFO] Exit camera released")
            except Exception as e:
                print(f"[WARNING] Error releasing exit camera: {e}")

        # Release picamera2 resources if used
        if hasattr(self, 'picam2_entry') and self.picam2_entry is not None:
            try:
                self.picam2_entry.close()
                print("[INFO] Entry picamera2 closed")
            except Exception as e:
                print(f"[WARNING] Error closing entry picamera2: {e}")

        if hasattr(self, 'picam2_exit') and self.picam2_exit is not None:
            try:
                self.picam2_exit.close()
                print("[INFO] Exit picamera2 closed")
            except Exception as e:
                print(f"[WARNING] Error closing exit picamera2: {e}")

        # Destroy OpenCV windows
        try:
            cv2.destroyAllWindows()
            print("[INFO] OpenCV windows closed")
        except Exception as e:
            print(f"[WARNING] Error closing OpenCV windows: {e}")

        # Stop API worker thread
        try:
            if hasattr(self, 'api_request_queue'):
                self.api_request_queue.put(None)  # Signal to stop
            if hasattr(self, 'api_thread_pool'):
                self.api_thread_pool.shutdown(wait=False)
            print("[INFO] API worker threads stopped")
        except Exception as e:
            print(f"[WARNING] Error stopping API worker threads: {e}")

        # Stop SignalR client
        #try:
        #    if hasattr(self, 'signalr_client') and self.signalr_client:
        #        self.signalr_client.stop()
        #        print("[INFO] SignalR client stopped")
        #except Exception as e:
        #    print(f"[WARNING] Error stopping SignalR client: {e}")
        if self.rabbitmq_listener:
            self.rabbitmq_listener.stop()

        # Log system shutdown
        try:
            if hasattr(self, 'access_logger'):
                self.access_logger.log_access(
                    employee_id="SYSTEM",
                    employee_name="System Shutdown",
                    log_type=AccessLogType.EXIT,
                    success=True,
                    message="System stopped normally and door closed",
                    async_log=False  # Ensure log is written before exit
                )
        except Exception as e:
            print(f"[WARNING] Could not write shutdown log: {e}")

        print("[INFO] System stopped and resources cleaned up")


if __name__ == "__main__":
    # Initialize and run the system
    door_system = None


    def cleanup_at_exit():
        """Hàm được gọi khi chương trình thoát"""
        global door_system
        if door_system is not None:
            print("[INFO] Running cleanup at exit...")
            try:
                door_system.cleanup()
            except Exception as e:
                print(f"[ERROR] Error during cleanup at exit: {e}")


    # Đăng ký hàm cleanup khi thoát
    atexit.register(cleanup_at_exit)

    try:
        # Khởi tạo hệ thống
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


        # Đăng ký xử lý tín hiệu
        def signal_handler(sig, frame):
            print("\n[INFO] Shutdown signal received, cleaning up...")
            if door_system is not None:
                door_system.cleanup()
            sys.exit(0)


        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

        # Chạy hệ thống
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