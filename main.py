# import time
# import cv2
# import os
# import platform
# import threading
# import numpy as np
# import queue
# from concurrent.futures import ThreadPoolExecutor
#
# # Check system environment
# IS_RASPBERRY_PI = platform.system() == "Linux" and platform.machine().startswith(("arm", "aarch"))
# print(f"[INFO] Running on: {platform.system()} {platform.machine()}")
# print(f"[INFO] Raspberry Pi detected: {IS_RASPBERRY_PI}")
#
# # Import custom modules
# from face_recognizer import SimpleFaceRecognizer
# from door_controller import DoorController
# from ui_helper import UIHelper
# from api_service import create_api_service_from_config, APIResponse
# from access_logger import AccessLogger, AccessLogType
# from signalr_client import SignalRClient
# import config
#
# class FaceRecognitionDoorSystem:
#     def __init__(self):
#         # Initialize cameras
#         print("[INFO] Initializing cameras...")
#         self.entry_camera = None
#         self.exit_camera = None
#         self.picam2_entry = None
#         self.picam2_exit = None
#         self.init_cameras()
#
#         # Initialize face recognizer
#         self.face_recognizer = SimpleFaceRecognizer(threshold=config.RECOGNITION_THRESHOLD)
#
#         # Load model theo đường dẫn trong config
#         try:
#             model_path = os.path.join(config.MODELS_DIRECTORY, config.MODEL_PATH)
#             if os.path.exists(model_path):
#                 self.face_recognizer.load_employee_db(model_path)
#                 print(f"[INFO] Loaded model from: {model_path}")
#             else:
#                 print(f"[WARNING] Model file not found at: {model_path}")
#                 # Tìm model mới nhất trong thư mục models nếu không tìm thấy model chỉ định
#                 self._load_latest_model()
#         except Exception as e:
#             print(f"[ERROR] Error loading model: {e}")
#             self._load_latest_model()
#
#         # Initialize door controller
#         self.door_controller = DoorController(
#             pin_a1a=config.MOTOR_PIN_A1A,
#             pin_a2b=config.MOTOR_PIN_A2B
#         )
#
#         # Initialize UI helper for entry and exit cameras
#         self.entry_ui_helper = UIHelper(max_frames=config.MAX_STABLE_FRAMES, camera_type="ENTRY")
#         self.exit_ui_helper = UIHelper(max_frames=config.MAX_STABLE_FRAMES, camera_type="EXIT")
#
#         # Initialize API service if enabled
#         self.api_service = None
#         if hasattr(config, 'ENABLE_API_VERIFICATION') and config.ENABLE_API_VERIFICATION:
#             self.api_service = create_api_service_from_config(config)
#             print(f"[INFO] API service initialized with URL: {config.API_BASE_URL}")
#         else:
#             print("[INFO] API verification is disabled")
#
#         # Initialize access logger
#         self.access_logger = AccessLogger(
#             api_service=self.api_service,
#             log_to_api=getattr(config, 'LOG_ACCESS_TO_API', False)
#         )
#
#         # Set up employee information cache
#         self.recognized_employee_info = {}
#         self.api_lock = threading.Lock()
#
#         # Set up API request queue and thread pool for async processing
#         self.api_request_queue = queue.Queue()
#         self.api_thread_pool = ThreadPoolExecutor(max_workers=2)
#         self.api_worker_thread = threading.Thread(target=self.api_worker, daemon=True)
#         self.api_worker_thread.start()
#
#         # Set up frame processing variables
#         self.current_processing_id = None
#         self.last_api_call_time = 0
#         self.api_throttle_interval = 0.5  # seconds between API calls
#
#         # Initialize SignalR client for model updates
#         if hasattr(config, 'ENABLE_MODEL_AUTO_UPDATE') and config.ENABLE_MODEL_AUTO_UPDATE:
#             self.signalr_client = SignalRClient()
#             self.signalr_client.start(model_update_callback=self.on_model_update)
#             print("[INFO] SignalR client started for model updates")
#         else:
#             self.signalr_client = None
#             print("[INFO] Model auto-update is disabled")
#
#         print("[INFO] Face recognition system initialized")
#
#     def init_cameras(self):
#         """Initialize entry and exit cameras"""
#         try:
#             if IS_RASPBERRY_PI:
#                 try:
#                     # Try to use libcamera for Raspberry Pi
#                     from picamera2 import Picamera2
#                     # Initialize the first camera (entry)
#                     self.picam2_entry = Picamera2(0)  # Camera/Disp 1 for entry
#                     camera_config = self.picam2_entry.create_preview_configuration(
#                         main={"size": (config.CAMERA_WIDTH, config.CAMERA_HEIGHT)})
#                     self.picam2_entry.configure(camera_config)
#                     self.picam2_entry.start()
#                     print("[INFO] Entry camera initialized using libcamera")
#
#                     # Initialize the second camera (exit) if DUAL_CAMERA_MODE is enabled
#                     if hasattr(config, 'DUAL_CAMERA_MODE') and config.DUAL_CAMERA_MODE:
#                         try:
#                             self.picam2_exit = Picamera2(1)  # Camera/Disp 2 for exit
#                             camera_config = self.picam2_exit.create_preview_configuration(
#                                 main={"size": (config.CAMERA_WIDTH, config.CAMERA_HEIGHT)})
#                             self.picam2_exit.configure(camera_config)
#                             self.picam2_exit.start()
#                             print("[INFO] Exit camera initialized using libcamera")
#                         except Exception as e:
#                             print(f"[WARNING] Could not initialize exit camera: {e}")
#                             self.picam2_exit = None
#                 except Exception as e:
#                     print(f"[WARNING] Could not initialize picamera2, falling back to OpenCV: {e}")
#                     # Fall back to OpenCV
#                     self.entry_camera = cv2.VideoCapture(0)
#                     if self.entry_camera.isOpened():
#                         self.entry_camera.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
#                         self.entry_camera.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
#                         print("[INFO] Entry camera initialized using OpenCV")
#
#                     # Initialize exit camera if DUAL_CAMERA_MODE is enabled
#                     if hasattr(config, 'DUAL_CAMERA_MODE') and config.DUAL_CAMERA_MODE:
#                         try:
#                             self.exit_camera = cv2.VideoCapture(1)
#                             if self.exit_camera.isOpened():
#                                 self.exit_camera.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
#                                 self.exit_camera.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
#                                 print("[INFO] Exit camera initialized using OpenCV")
#                             else:
#                                 print("[WARNING] Exit camera could not be opened")
#                                 self.exit_camera = None
#                         except Exception as e:
#                             print(f"[WARNING] Could not initialize exit camera: {e}")
#                             self.exit_camera = None
#             else:
#                 # Regular OpenCV camera for non-Pi platforms
#                 self.entry_camera = cv2.VideoCapture(0)
#                 if self.entry_camera.isOpened():
#                     self.entry_camera.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
#                     self.entry_camera.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
#                     print("[INFO] Entry camera initialized using OpenCV")
#                 else:
#                     print("[WARNING] Entry camera could not be opened")
#                     self.entry_camera = None
#
#                 # Initialize exit camera if DUAL_CAMERA_MODE is enabled
#                 if hasattr(config, 'DUAL_CAMERA_MODE') and config.DUAL_CAMERA_MODE:
#                     try:
#                         self.exit_camera = cv2.VideoCapture(1)
#                         if self.exit_camera.isOpened():
#                             self.exit_camera.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
#                             self.exit_camera.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
#                             print("[INFO] Exit camera initialized using OpenCV")
#                         else:
#                             print("[WARNING] Exit camera could not be opened")
#                             self.exit_camera = None
#                     except Exception as e:
#                         print(f"[WARNING] Could not initialize exit camera: {e}")
#                         self.exit_camera = None
#         except Exception as e:
#             print(f"[ERROR] Failed to initialize cameras: {e}")
#             self.entry_camera = None
#             self.exit_camera = None
#
#     def _load_latest_model(self):
#         """
#         Tìm và tải model mới nhất trong thư mục models
#         """
#         try:
#             # Đảm bảo thư mục models tồn tại
#             if not os.path.exists(config.MODELS_DIRECTORY):
#                 os.makedirs(config.MODELS_DIRECTORY)
#                 print(f"[INFO] Created models directory: {config.MODELS_DIRECTORY}")
#                 return False
#
#             # Tìm tất cả các file pkl trong thư mục models
#             model_files = [f for f in os.listdir(config.MODELS_DIRECTORY) if f.endswith('_model.pkl')]
#
#             if not model_files:
#                 print("[WARNING] No model files found in models directory")
#                 return False
#
#             # Sắp xếp theo thời gian sửa đổi gần nhất
#             model_files.sort(key=lambda x: os.path.getmtime(os.path.join(config.MODELS_DIRECTORY, x)), reverse=True)
#
#             # Lấy file mới nhất
#             latest_model = model_files[0]
#             model_path = os.path.join(config.MODELS_DIRECTORY, latest_model)
#
#             # Tải model
#             success = self.face_recognizer.load_employee_db(model_path)
#             if success:
#                 print(f"[INFO] Loaded latest model: {model_path}")
#                 # Cập nhật cấu hình
#                 config.MODEL_PATH = latest_model
#                 return True
#             else:
#                 print(f"[ERROR] Failed to load latest model: {model_path}")
#                 return False
#
#         except Exception as e:
#             print(f"[ERROR] Error loading latest model: {e}")
#             return False
#
#     def on_model_update(self, model_path):
#         """Callback khi model được cập nhật từ SignalR"""
#         try:
#             print(f"[INFO] Received model update notification: {model_path}")
#
#             # Reload model
#             if os.path.exists(model_path):
#                 success = self.face_recognizer.load_employee_db(model_path)
#                 if success:
#                     print(f"[INFO] Model successfully updated to: {model_path}")
#
#                     # Cập nhật MODEL_PATH trong config
#                     # Lấy tên file từ đường dẫn đầy đủ
#                     model_filename = os.path.basename(model_path)
#                     config.MODEL_PATH = model_filename
#                     print(f"[INFO] Updated MODEL_PATH in config to: {model_filename}")
#                 else:
#                     print(f"[ERROR] Failed to load updated model from: {model_path}")
#             else:
#                 print(f"[ERROR] Model file not found at: {model_path}")
#         except Exception as e:
#             print(f"[ERROR] Error handling model update: {e}")
#
#     def api_worker(self):
#         """Background worker thread to process API requests"""
#         while True:
#             try:
#                 # Get request from queue
#                 request = self.api_request_queue.get()
#                 if request is None:
#                     break
#
#                 employee_id, access_type = request
#
#                 # Check cache first
#                 with self.api_lock:
#                     cache_key = f"{employee_id}_{access_type}"
#                     cache_entry = self.recognized_employee_info.get(cache_key)
#                     # Return if we have a fresh cache entry (less than 30 seconds old)
#                     if cache_entry and (time.time() - cache_entry.get('last_verified', 0)) < 30:
#                         self.api_request_queue.task_done()
#                         continue
#
#                 # Make actual API call
#                 try:
#                     print(f"[INFO] Making API call to verify employee ID: {employee_id} for {access_type}")
#
#                     # Create a request object for the API
#                     access_request = {
#                         "employeeId": employee_id,
#                         "gateId": config.GATE_ID,
#                         "accessType": access_type
#                     }
#
#                     # Call the check-access API endpoint
#                     response = self.api_service.check_employee_access(access_request)
#
#                     if response.success and response.data:
#                         # Extract data from the response
#                         employee_name = response.data.get('employeeName', '')
#                         has_access = response.data.get('hasAccessPermission', False)
#                         status_str = "Authorized" if has_access else "Denied"
#
#                         # Update cache
#                         with self.api_lock:
#                             self.recognized_employee_info[cache_key] = {
#                                 'employee_name': employee_name,
#                                 'is_authorized': has_access,
#                                 'last_verified': time.time(),
#                                 'api_message': f"API: {status_str}",
#                                 'access_denied_reason': response.data.get('accessDeniedReason',
#                                                                           '') if not has_access else ""
#                             }
#
#                         print(f"[INFO] API result: {status_str}, Name: {employee_name}")
#                     else:
#                         error_message = response.message or "Employee information not found"
#                         print(f"[WARNING] API did not return valid data: {error_message}")
#
#                         # Add to cache to prevent repeated failed calls
#                         with self.api_lock:
#                             self.recognized_employee_info[cache_key] = {
#                                 'employee_name': "",  # Don't display anything if verification fails
#                                 'is_authorized': False,
#                                 'last_verified': time.time(),
#                                 'api_message': error_message,
#                                 'access_denied_reason': error_message
#                             }
#                 except Exception as e:
#                     error_msg = f"API Error: {str(e)}"
#                     print(f"[ERROR] {error_msg}")
#
#                     # Add to cache to prevent repeated failed calls
#                     with self.api_lock:
#                         self.recognized_employee_info[cache_key] = {
#                             'employee_name': "",  # Don't display anything if verification fails
#                             'is_authorized': False,
#                             'last_verified': time.time(),
#                             'api_message': error_msg,
#                             'access_denied_reason': error_msg
#                         }
#
#                 self.api_request_queue.task_done()
#             except Exception as e:
#                 print(f"[ERROR] Error in API worker thread: {e}")
#                 if self.api_request_queue.qsize() > 0:
#                     self.api_request_queue.task_done()
#
#     def get_employee_info_from_cache(self, employee_id, access_type):
#         """Get employee information from cache"""
#         with self.api_lock:
#             cache_key = f"{employee_id}_{access_type}"
#             if cache_key in self.recognized_employee_info:
#                 info = self.recognized_employee_info[cache_key]
#                 return (
#                     info.get('is_authorized', False),
#                     info.get('employee_name', ""),  # Return empty string if not found
#                     info.get('api_message', "From cache"),
#                     info.get('access_denied_reason', "")
#                 )
#             return False, "Verifying...", "Pending verification", ""  # Default values
#
#     def request_employee_verification(self, employee_id, access_type):
#         """Queue an employee verification request for async processing"""
#         current_time = time.time()
#
#         # Check if we need to throttle API calls
#         if current_time - self.last_api_call_time < self.api_throttle_interval:
#             return
#
#         self.last_api_call_time = current_time
#
#         # Add to queue for processing
#         try:
#             self.api_request_queue.put((employee_id, access_type))
#         except Exception as e:
#             print(f"[ERROR] Error adding to API queue: {e}")
#
#     def process_entry_frame(self, frame):
#         """Process frame from entry camera"""
#         # Create UI interface and get detection box position
#         processed_frame, (box_x, box_y, box_width, box_height) = self.entry_ui_helper.draw_ui(
#             frame,
#             self.door_controller.is_door_open()
#         )
#
#         # Extract face region from frame
#         if frame is not None and box_y + box_height <= frame.shape[0] and box_x + box_width <= frame.shape[1]:
#             face_region = frame[box_y:box_y + box_height, box_x:box_x + box_width]
#
#             if face_region.size > 0:  # Ensure valid crop region
#                 employee_id, confidence = self.face_recognizer.recognize(face_region)
#
#                 if employee_id is not None:
#                     # Queue API verification for ENTRY - this is non-blocking
#                     self.request_employee_verification(employee_id, "ENTRY")
#
#                     # Get from cache (will be populated by async worker thread)
#                     is_authorized, employee_name, api_message, access_denied_reason = self.get_employee_info_from_cache(
#                         employee_id, "ENTRY")
#
#                     # Display name or verification status message
#                     display_name = employee_name if employee_name else "Verifying..."
#
#                     # Update UI with recognition results
#                     processed_frame, _ = self.entry_ui_helper.draw_ui(
#                         frame,
#                         self.door_controller.is_door_open(),
#                         name=display_name,
#                         confidence=confidence
#                     )
#
#                     # Check if authorized and detection is stable
#                     if is_authorized and self.entry_ui_helper.is_stable_detection(employee_id):
#                         # Check conditions to open door
#                         current_time = time.time()
#                         last_open_time = self.door_controller.get_last_open_time()
#
#                         if not self.door_controller.is_door_open() and (
#                                 current_time - last_open_time) >= config.MIN_OPEN_INTERVAL:
#                             self.door_controller.open_door()
#                             # Log successful access
#                             self.access_logger.log_access(
#                                 employee_id=employee_id,
#                                 employee_name=employee_name,
#                                 log_type=AccessLogType.ENTRY,
#                                 success=True,
#                                 message=api_message,
#                                 async_log=True  # Use async logging
#                             )
#                         elif self.door_controller.is_door_open() and (
#                                 current_time - last_open_time) >= config.DOOR_OPEN_DURATION:
#                             self.door_controller.close_door()
#                     elif self.entry_ui_helper.is_stable_detection(employee_id) and not is_authorized:
#                         # Show access denied reason if available
#                         if access_denied_reason:
#                             # Display access denied message and reason
#                             cv2.putText(processed_frame, "ACCESS DENIED",
#                                         (int(frame.shape[1] / 2) - 150, 30),
#                                         cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
#                             cv2.putText(processed_frame, access_denied_reason,
#                                         (30, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
#                         else:
#                             # Display only access denied message
#                             cv2.putText(processed_frame, "ACCESS DENIED",
#                                         (int(frame.shape[1] / 2) - 150, 30),
#                                         cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
#
#                         # Log denied access
#                         self.access_logger.log_access(
#                             employee_id=employee_id,
#                             employee_name=employee_name if employee_name else f"Unknown {employee_id}",
#                             log_type=AccessLogType.DENIED,
#                             success=False,
#                             message=f"Entry denied: {access_denied_reason if access_denied_reason else api_message}",
#                             async_log=True  # Use async logging
#                         )
#                 else:
#                     # Update UI when no recognition
#                     processed_frame, _ = self.entry_ui_helper.draw_ui(
#                         frame,
#                         self.door_controller.is_door_open(),
#                         name=None
#                     )
#
#         return processed_frame
#
#     def process_exit_frame(self, frame):
#         """Process frame from exit camera"""
#         if frame is None:
#             # Return a blank frame if the input is None
#             blank_frame = np.zeros((config.CAMERA_HEIGHT, config.CAMERA_WIDTH, 3), dtype=np.uint8)
#             return self.exit_ui_helper.draw_ui(blank_frame, self.door_controller.is_door_open())[0]
#
#         # Create UI interface and get detection box position
#         processed_frame, (box_x, box_y, box_width, box_height) = self.exit_ui_helper.draw_ui(
#             frame,
#             self.door_controller.is_door_open()
#         )
#
#         # Extract face region from frame
#         if box_y + box_height <= frame.shape[0] and box_x + box_width <= frame.shape[1]:
#             face_region = frame[box_y:box_y + box_height, box_x:box_x + box_width]
#
#             if face_region.size > 0:  # Ensure valid crop region
#                 employee_id, confidence = self.face_recognizer.recognize(face_region)
#
#                 if employee_id is not None:
#                     # Queue API verification for EXIT - this is non-blocking
#                     self.request_employee_verification(employee_id, "EXIT")
#
#                     # Get from cache (will be populated by async worker thread)
#                     is_authorized, employee_name, api_message, access_denied_reason = self.get_employee_info_from_cache(
#                         employee_id, "EXIT")
#
#                     # Display name or verification status message
#                     display_name = employee_name if employee_name else "Verifying..."
#
#                     # Update UI with recognition results
#                     processed_frame, _ = self.exit_ui_helper.draw_ui(
#                         frame,
#                         self.door_controller.is_door_open(),
#                         name=display_name,
#                         confidence=confidence
#                     )
#
#                     # Check if authorized and detection is stable
#                     if is_authorized and self.exit_ui_helper.is_stable_detection(employee_id):
#                         # Check conditions to open door
#                         current_time = time.time()
#                         last_open_time = self.door_controller.get_last_open_time()
#
#                         if not self.door_controller.is_door_open() and (
#                                 current_time - last_open_time) >= config.MIN_OPEN_INTERVAL:
#                             self.door_controller.open_door()
#                             # Log successful exit
#                             self.access_logger.log_access(
#                                 employee_id=employee_id,
#                                 employee_name=employee_name,
#                                 log_type=AccessLogType.EXIT,
#                                 success=True,
#                                 message=api_message,
#                                 async_log=True  # Use async logging
#                             )
#                         elif self.door_controller.is_door_open() and (
#                                 current_time - last_open_time) >= config.DOOR_OPEN_DURATION:
#                             self.door_controller.close_door()
#                     elif self.exit_ui_helper.is_stable_detection(employee_id) and not is_authorized:
#                         # Show access denied reason if available
#                         if access_denied_reason:
#                             # Display access denied message and reason
#                             cv2.putText(processed_frame, "ACCESS DENIED",
#                                         (int(frame.shape[1] / 2) - 150, 30),
#                                         cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
#                             cv2.putText(processed_frame, access_denied_reason,
#                                         (30, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
#                         else:
#                             # Display only access denied message
#                             cv2.putText(processed_frame, "ACCESS DENIED",
#                                         (int(frame.shape[1] / 2) - 150, 30),
#                                         cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
#
#                         # Log denied access
#                         self.access_logger.log_access(
#                             employee_id=employee_id,
#                             employee_name=employee_name if employee_name else f"Unknown {employee_id}",
#                             log_type=AccessLogType.DENIED,
#                             success=False,
#                             message=f"Exit denied: {access_denied_reason if access_denied_reason else api_message}",
#                             async_log=True  # Use async logging
#                         )
#                 else:
#                     # Update UI when no recognition
#                     processed_frame, _ = self.exit_ui_helper.draw_ui(
#                         frame,
#                         self.door_controller.is_door_open(),
#                         name=None
#                     )
#
#         return processed_frame
#
#     def get_camera_frame(self, camera_type):
#         """Get frame from specified camera type (entry or exit)"""
#         try:
#             if camera_type == 'entry':
#                 if hasattr(self, 'picam2_entry') and self.picam2_entry is not None:
#                     # Get frame from picamera2 for entry
#                     frame = self.picam2_entry.capture_array()
#                     # Convert from BGR to RGB if needed
#                     frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
#                     return frame
#                 elif hasattr(self, 'entry_camera') and self.entry_camera is not None and self.entry_camera.isOpened():
#                     # Get frame from OpenCV camera for entry
#                     ret, frame = self.entry_camera.read()
#                     if ret:
#                         return frame
#             elif camera_type == 'exit':
#                 if hasattr(self, 'picam2_exit') and self.picam2_exit is not None:
#                     # Get frame from picamera2 for exit
#                     frame = self.picam2_exit.capture_array()
#                     # Convert from BGR to RGB if needed
#                     frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
#                     return frame
#                 elif hasattr(self, 'exit_camera') and self.exit_camera is not None and self.exit_camera.isOpened():
#                     # Get frame from OpenCV camera for exit
#                     ret, frame = self.exit_camera.read()
#                     if ret:
#                         return frame
#             return None
#         except Exception as e:
#             print(f"[WARNING] Error getting {camera_type} camera frame: {e}")
#             return None
#
#     def run(self):
#         """Run the face recognition system"""
#         try:
#             print("[INFO] Starting face recognition system...")
#             frame_counter = 0
#             last_fps_check = time.time()
#             frames_count = 0
#
#             # Prepare dummy frames if cameras don't work
#             entry_dummy_frame = None
#             exit_dummy_frame = None
#
#             # Set up fullscreen window if SHOW_WINDOW = True
#             if config.SHOW_WINDOW or not IS_RASPBERRY_PI:
#                 # Create named windows
#                 cv2.namedWindow('Entry Camera', cv2.WINDOW_NORMAL)
#                 if (hasattr(self, 'exit_camera') and self.exit_camera is not None) or \
#                         (hasattr(self, 'picam2_exit') and self.picam2_exit is not None):
#                     cv2.namedWindow('Exit Camera', cv2.WINDOW_NORMAL)
#
#                 # Set window size (can be adjusted as needed)
#                 cv2.resizeWindow('Entry Camera', config.CAMERA_WIDTH, config.CAMERA_HEIGHT)
#                 if (hasattr(self, 'exit_camera') and self.exit_camera is not None) or \
#                         (hasattr(self, 'picam2_exit') and self.picam2_exit is not None):
#                     cv2.resizeWindow('Exit Camera', config.CAMERA_WIDTH, config.CAMERA_HEIGHT)
#
#                 print(f"[INFO] Display windows initialized")
#
#             while True:
#                 # Get frame from entry camera (or create dummy frame)
#                 entry_frame = self.get_camera_frame('entry')
#                 if entry_frame is None:
#                     if entry_dummy_frame is None:
#                         # Create dummy frame
#                         entry_dummy_frame = np.zeros((config.CAMERA_HEIGHT, config.CAMERA_WIDTH, 3), dtype=np.uint8)
#                         cv2.putText(entry_dummy_frame, "Entry Camera not working", (50, config.CAMERA_HEIGHT // 2),
#                                     cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
#                     entry_frame = entry_dummy_frame
#
#                 # Process entry frame
#                 processed_entry_frame = self.process_entry_frame(entry_frame)
#
#                 # Get frame from exit camera if available
#                 exit_frame = None
#                 processed_exit_frame = None
#
#                 if (hasattr(self, 'exit_camera') and self.exit_camera is not None) or \
#                         (hasattr(self, 'picam2_exit') and self.picam2_exit is not None):
#                     exit_frame = self.get_camera_frame('exit')
#                     if exit_frame is None:
#                         if exit_dummy_frame is None:
#                             # Create dummy frame
#                             exit_dummy_frame = np.zeros((config.CAMERA_HEIGHT, config.CAMERA_WIDTH, 3), dtype=np.uint8)
#                             cv2.putText(exit_dummy_frame, "Exit Camera not working", (50, config.CAMERA_HEIGHT // 2),
#                                         cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
#                         exit_frame = exit_dummy_frame
#
#                     # Process exit frame
#                     processed_exit_frame = self.process_exit_frame(exit_frame)
#
#                 # Calculate FPS
#                 frames_count += 1
#                 if time.time() - last_fps_check >= 1.0:
#                     fps = frames_count / (time.time() - last_fps_check)
#                     # Add FPS to frames
#                     cv2.putText(processed_entry_frame, f"FPS: {fps:.2f}", (10, 70),
#                                 cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
#                     if processed_exit_frame is not None:
#                         cv2.putText(processed_exit_frame, f"FPS: {fps:.2f}", (10, 70),
#                                     cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
#                     frames_count = 0
#                     last_fps_check = time.time()
#
#                 # Display frames if SHOW_WINDOW = True or not on Raspberry Pi
#                 if config.SHOW_WINDOW or not IS_RASPBERRY_PI:
#                     cv2.imshow('Entry Camera', processed_entry_frame)
#                     if processed_exit_frame is not None:
#                         cv2.imshow('Exit Camera', processed_exit_frame)
#
#                     # Exit on 'q' key press or ESC
#                     key = cv2.waitKey(1) & 0xFF
#                     if key == ord('q') or key == 27:  # q or ESC
#                         break
#                 else:
#                     # Log for Raspberry Pi when not showing window
#                     frame_counter += 1
#                     if frame_counter % 30 == 0:  # Log every 30 frames
#                         print("[INFO] System running (no GUI display)")
#
#                 # Small delay to reduce CPU load
#                 time.sleep(0.01)
#
#         except KeyboardInterrupt:
#             print("[INFO] System stopped by user")
#         except Exception as e:
#             print(f"[ERROR] Unexpected error: {e}")
#         finally:
#             self.cleanup()

# simple_main.py
import time
import cv2
import os
import platform
import threading
import numpy as np

# Kiểm tra môi trường
IS_RASPBERRY_PI = platform.system() == "Linux" and platform.machine().startswith(("arm", "aarch"))
print(f"[INFO] Running on: {platform.system()} {platform.machine()}")
print(f"[INFO] Raspberry Pi detected: {IS_RASPBERRY_PI}")

print("[INFO] Khởi tạo Door Controller...")
from door_controller import DoorController

door = DoorController(pin_a1a=14, pin_a2b=15)
print("[INFO] Door Controller đã được khởi tạo.")

print("[INFO] Khởi tạo UI Helper...")
from ui_helper import UIHelper

entry_ui = UIHelper(max_frames=10, camera_type="ENTRY")
print("[INFO] UI Helper đã được khởi tạo.")

print("[INFO] Thử khởi tạo camera...")
try:
    camera = None
    if IS_RASPBERRY_PI:
        try:
            from picamera2 import Picamera2

            print("[INFO] Đã import picamera2")
            picam = Picamera2(0)
            print("[INFO] Đã tạo đối tượng Picamera2")
            config = picam.create_preview_configuration(main={"size": (640, 480)})
            print("[INFO] Đã tạo cấu hình camera")
            picam.configure(config)
            print("[INFO] Đã cấu hình camera")
            picam.start()
            print("[INFO] Đã bắt đầu camera")
            camera = "picam"
        except Exception as e:
            print(f"[WARNING] Không thể khởi tạo picamera2: {e}")
            try:
                print("[INFO] Thử dùng OpenCV camera...")
                camera = cv2.VideoCapture(0)
                if camera.isOpened():
                    print("[INFO] Đã khởi tạo camera OpenCV")
                else:
                    print("[WARNING] Không thể mở camera với OpenCV")
                    camera = None
            except Exception as e:
                print(f"[ERROR] Lỗi khi khởi tạo camera OpenCV: {e}")
                camera = None
    else:
        try:
            camera = cv2.VideoCapture(0)
            if camera.isOpened():
                print("[INFO] Đã khởi tạo camera OpenCV")
            else:
                print("[WARNING] Không thể mở camera với OpenCV")
                camera = None
        except Exception as e:
            print(f"[ERROR] Lỗi khi khởi tạo camera OpenCV: {e}")
            camera = None

    # Tạo window hiển thị
    print("[INFO] Tạo window hiển thị...")
    cv2.namedWindow("Camera", cv2.WINDOW_NORMAL)

    # Tạo dummy frame
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    cv2.putText(dummy_frame, "Camera Test", (50, 240), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)

    # Thử hiển thị
    print("[INFO] Hiển thị frame đầu tiên...")
    cv2.imshow("Camera", dummy_frame)
    cv2.waitKey(1)

    print("[INFO] Bắt đầu vòng lặp chính...")
    for i in range(50):  # Chạy trong 5 giây
        print(f"Frame {i}/50")

        if camera == "picam":
            frame = picam.capture_array()
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        elif camera is not None and camera.isOpened():
            ret, frame = camera.read()
            if not ret:
                frame = dummy_frame
        else:
            frame = dummy_frame

        # Hiển thị frame
        cv2.imshow("Camera", frame)
        key = cv2.waitKey(100) & 0xFF
        if key == 27 or key == ord('q'):  # ESC hoặc q
            break

        time.sleep(0.1)

    print("[INFO] Đóng camera và cleanup...")
    if camera == "picam":
        picam.close()
    elif camera is not None:
        camera.release()
    cv2.destroyAllWindows()

except Exception as e:
    print(f"[ERROR] Lỗi không mong đợi: {e}")

print("[INFO] Chương trình kết thúc.")