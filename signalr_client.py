import os
import time
import json
import threading
import logging
import requests
import uuid
from signalrcore.hub_connection_builder import HubConnectionBuilder
import config

# Cấu hình logging
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("SignalRClient")


class SignalRClient:
    """
    Client SignalR để kết nối với backend và lắng nghe sự kiện ModelDeployment
    """

    def __init__(self):
        self.company_id = config.COMPANY_ID
        self.device_id = config.DEVICE_NAME or f"device-{str(uuid.uuid4())[:8]}"  # Tạo device ID nếu không có
        self.hub_url = config.SIGNALR_HUB_URL
        self.connection = None
        self.connected = False
        self.reconnect_interval = 5  # Số giây giữa các lần thử kết nối lại
        self.max_reconnect_attempts = 30  # Số lần thử kết nối lại tối đa
        self.reconnect_attempt = 0
        self.model_update_callback = None
        self.connection_thread = None
        self.is_running = False

        # Ensure models directory exists
        os.makedirs(config.MODELS_DIRECTORY, exist_ok=True)

        logger.info(f"SignalR client initialized for company: {self.company_id}, device: {self.device_id}")

    def start(self, model_update_callback=None):
        """
        Bắt đầu kết nối đến SignalR hub

        Args:
            model_update_callback: Hàm callback khi có cập nhật model mới
        """
        if not config.ENABLE_MODEL_AUTO_UPDATE:
            logger.info("Model auto-update is disabled in config")
            return

        self.model_update_callback = model_update_callback
        self.is_running = True

        # Khởi động kết nối trong một thread riêng
        self.connection_thread = threading.Thread(target=self._connect_and_listen, daemon=True)
        self.connection_thread.start()

        logger.info("SignalR client started in background thread")

    def _connect_and_listen(self):
        """
        Thiết lập kết nối đến SignalR hub và đăng ký các event handlers
        """
        while self.is_running and (
                self.reconnect_attempt < self.max_reconnect_attempts or self.max_reconnect_attempts <= 0):
            try:
                # Tạo connection
                self.connection = HubConnectionBuilder() \
                    .with_url(self.hub_url) \
                    .configure_logging(logging.INFO) \
                    .with_automatic_reconnect({
                    "type": "raw",
                    "keep_alive_interval": 10,
                    "reconnect_interval": 5,
                    "max_attempts": 5
                }) \
                    .build()

                # Đăng ký các event handlers
                self._register_handlers()

                # Bắt đầu kết nối
                self.connection.start()
                logger.info(f"Connected to SignalR hub: {self.hub_url}")
                self.connected = True
                self.reconnect_attempt = 0

                # Đăng ký thiết bị với server - cho phép server gửi thông báo riêng đến thiết bị
                self._register_device()

                # Duy trì kết nối cho đến khi dừng
                while self.connected and self.is_running:
                    time.sleep(1)

            except Exception as e:
                self.connected = False
                self.reconnect_attempt += 1
                logger.error(f"SignalR connection error (attempt {self.reconnect_attempt}): {str(e)}")

                # Đợi trước khi thử kết nối lại
                time.sleep(self.reconnect_interval)

        if self.reconnect_attempt >= self.max_reconnect_attempts and self.max_reconnect_attempts > 0:
            logger.error(f"Exceeded maximum reconnection attempts ({self.max_reconnect_attempts}). Giving up.")

    def _register_handlers(self):
        """
        Đăng ký các event handlers cho các sự kiện từ SignalR hub
        """
        # Handler chỉ cho sự kiện ModelDeployment
        self.connection.on("ModelDeployment", self._on_model_deployment)

        # Handler cho sự kiện reconnect
        self.connection.on_reconnect(lambda: logger.info("SignalR connection re-established"))

        # Handler cho sự kiện close
        self.connection.on_close(lambda: self._on_connection_closed())

    def _register_device(self):
        """
        Đăng ký thiết bị với hub để nhận thông báo
        """
        try:
            # Gọi phương thức RegisterDevice trên hub
            self.connection.send("RegisterDevice", [self.device_id, self.company_id])
            logger.info(f"Device registered with hub: {self.device_id} for company: {self.company_id}")
        except Exception as e:
            logger.error(f"Error registering device: {str(e)}")

    def _on_model_deployment(self, *args):
        """
        Xử lý khi nhận được sự kiện triển khai model

        Note: Sử dụng *args để xử lý số lượng tham số khác nhau có thể nhận được từ hub
        """
        try:
            logger.info(f"Received model deployment event with args: {args}")

            # Xử lý trường hợp khi args là tuple chứa list
            if len(args) == 1 and isinstance(args[0], list) and len(args[0]) >= 2:
                # Đây là trường hợp args = (['company_id', 'model_id'],)
                company_id, model_id = args[0][0], args[0][1]
            elif len(args) >= 2:
                # Nếu hub gửi đủ 2 tham số (company_id, model_id)
                company_id, model_id = args[0], args[1]
            elif len(args) == 1:
                # Các trường hợp khác khi chỉ có 1 tham số
                if isinstance(args[0], str):
                    # Thử parse nếu là JSON string
                    try:
                        data = json.loads(args[0])
                        company_id = data.get('companyId') or self.company_id
                        model_id = data.get('modelId')
                    except json.JSONDecodeError:
                        # Nếu không phải JSON, sử dụng giá trị mặc định
                        company_id = self.company_id
                        model_id = args[0]
                elif isinstance(args[0], dict):
                    company_id = args[0].get('companyId') or self.company_id
                    model_id = args[0].get('modelId')
                else:
                    logger.error(f"Unexpected argument type: {type(args[0])}")
                    return
            else:
                logger.error(f"Not enough arguments received for model deployment: {args}")
                return

            logger.info(f"Processed model deployment for company: {company_id}, model: {model_id}")

            # Kiểm tra xem sự kiện có phải cho company của thiết bị này không
            if company_id != self.company_id:
                logger.info(f"Ignoring model deployment for different company: {company_id}")
                return

            # Nếu không có model_id, không thể tiếp tục
            if not model_id:
                logger.error("No model ID received, cannot proceed with deployment")
                return

            # Gọi API để lấy thông tin chi tiết về model
            model_info = self._get_model_info(model_id)
            if not model_info:
                logger.error(f"Could not retrieve model info for model ID: {model_id}")
                return

            # Tải và cập nhật model
            self._download_and_update_model(model_id, company_id)

        except Exception as e:
            logger.error(f"Error processing model deployment event: {str(e)}")

    def _get_model_info(self, model_id):
        """
        Gọi API để lấy thông tin chi tiết về model

        Args:
            model_id: ID của model cần lấy thông tin

        Returns:
            dict: Thông tin chi tiết về model hoặc None nếu có lỗi
        """
        try:
            # Sử dụng API mới để lấy thông tin model
            api_url = f"{config.API_BASE_URL}/api/models/{model_id}/info"

            logger.info(f"Getting model info from: {api_url}")

            # Gọi API
            response = requests.get(api_url, timeout=config.API_TIMEOUT)

            # Kiểm tra kết quả
            if response.status_code == 200:
                data = response.json()
                logger.info(f"Retrieved model info: {data}")
                return data
            else:
                # Thử API cũ nếu API mới không hoạt động
                api_url = f"{config.API_BASE_URL}/api/models/{model_id}"
                logger.info(f"Trying fallback API: {api_url}")
                response = requests.get(api_url, timeout=config.API_TIMEOUT)

                if response.status_code == 200:
                    logger.info("Retrieved model info using fallback API")
                    return response.json()
                else:
                    logger.error(f"API error getting model info: {response.status_code}, {response.text}")
                    return None

        except Exception as e:
            logger.error(f"Error getting model info: {str(e)}")
            return None

    def _download_and_update_model(self, model_id, company_id=None):
        """
        Tải model từ đường dẫn và cập nhật vào hệ thống

        Args:
            model_id: ID của model
            company_id: ID của công ty (nếu không có sẽ sử dụng self.company_id)
        """
        try:
            # Sử dụng company_id từ tham số hoặc từ instance
            if company_id is None:
                company_id = self.company_id

            # Tạo tên file model local dựa vào model_id
            model_filename = f"{model_id}_model.pkl"

            # Lưu vào thư mục gốc nếu MODELS_DIRECTORY chưa được cấu hình
            if not config.MODELS_DIRECTORY or config.MODELS_DIRECTORY == ".":
                local_model_path = model_filename
            else:
                local_model_path = os.path.join(config.MODELS_DIRECTORY, model_filename)

            logger.info(f"Downloading model to: {local_model_path}")

            # Sử dụng API mới để tải model
            model_url = f"{config.API_BASE_URL}/api/models/download/{model_id}"

            logger.info(f"Downloading model from URL: {model_url}")

            # Tải model từ server với timeout dài hơn vì file model có thể lớn
            response = requests.get(model_url, timeout=120)

            # Kiểm tra kết quả
            if response.status_code == 200:
                # Lưu file model
                with open(local_model_path, 'wb') as f:
                    f.write(response.content)

                logger.info(f"Model downloaded successfully to: {local_model_path}")

                # Cập nhật đường dẫn model trong cấu hình
                self._update_config(local_model_path)

                # Gọi callback nếu có
                if self.model_update_callback:
                    self.model_update_callback(local_model_path)

                # Báo cáo trạng thái thành công lên server (nếu có triển khai)
                try:
                    self._report_deployment_status(model_id, True, f"Successfully deployed to {self.device_id}")
                except Exception as report_ex:
                    logger.error(f"Error reporting success: {str(report_ex)}")
            else:
                error_msg = f"Error downloading model: {response.status_code}, {response.text}"
                logger.error(error_msg)

                # Báo cáo lỗi lên server (nếu có triển khai)
                try:
                    self._report_deployment_status(model_id, False, error_msg)
                except Exception as report_ex:
                    logger.error(f"Error reporting failure: {str(report_ex)}")

        except Exception as e:
            error_msg = f"Error downloading and updating model: {str(e)}"
            logger.error(error_msg)

            # Báo cáo lỗi lên server (nếu có triển khai)
            try:
                self._report_deployment_status(model_id, False, error_msg)
            except Exception as report_ex:
                logger.error(f"Error reporting exception: {str(report_ex)}")

    def _report_deployment_status(self, model_id, success, message):
        """
        Báo cáo trạng thái triển khai lên server

        Args:
            model_id: ID của model
            success: Trạng thái triển khai (thành công hay thất bại)
            message: Thông báo chi tiết
        """
        if self.connection and self.connected:
            try:
                # Gọi phương thức ReportDeploymentStatus trên hub
                self.connection.send("ReportDeploymentStatus",
                                     [self.device_id, self.company_id, model_id, success, message])
                logger.info(f"Reported deployment status to server: {success}, {message}")
            except Exception as e:
                logger.error(f"Error reporting deployment status: {str(e)}")

    def _update_config(self, model_path):
        """
        Cập nhật đường dẫn model trong cấu hình và lưu vào file config.py

        Args:
            model_path: Đường dẫn đến file model mới
        """
        try:
            # Lấy tên file từ đường dẫn đầy đủ
            model_filename = os.path.basename(model_path)

            # Cập nhật MODEL_PATH trong config runtime (chỉ tên file, không phải đường dẫn đầy đủ)
            config.MODEL_PATH = model_filename
            logger.info(f"Updated runtime MODEL_PATH to: {model_filename}")

            # Lưu thay đổi vào file config.py
            config_file_path = os.path.abspath(os.path.join(os.path.dirname(__file__), 'config.py'))
            if os.path.exists(config_file_path):
                # Đọc nội dung file config.py
                with open(config_file_path, 'r') as f:
                    config_content = f.read()

                # Tìm và thay thế giá trị MODEL_PATH
                import re
                pattern = r'MODEL_PATH\s*=\s*["\'].*?["\']'
                replacement = f'MODEL_PATH = "{model_filename}"'

                if re.search(pattern, config_content):
                    new_config = re.sub(pattern, replacement, config_content)

                    # Ghi lại vào file config.py
                    with open(config_file_path, 'w') as f:
                        f.write(new_config)

                    logger.info(f"Updated config.py with new MODEL_PATH: {model_filename}")
                else:
                    logger.warning("Could not find MODEL_PATH setting in config.py to update")
            else:
                logger.warning(f"Config file not found at {config_file_path}")

            # Tạo file trigger để thông báo cập nhật model
            trigger_dir = config.MODELS_DIRECTORY if config.MODELS_DIRECTORY else "."
            trigger_path = os.path.join(trigger_dir, "model_updated.trigger")

            with open(trigger_path, 'w') as f:
                f.write(f"{model_filename},{time.time()}")

            logger.info(f"Created model update trigger file: {trigger_path}")

        except Exception as e:
            logger.error(f"Error updating config: {str(e)}")

    def _on_connection_closed(self):
        """
        Xử lý khi kết nối bị đóng
        """
        logger.info("SignalR connection closed")
        self.connected = False

        # Tự động kết nối lại nếu vẫn đang chạy
        if self.is_running:
            self.reconnect_attempt += 1

            if self.reconnect_attempt < self.max_reconnect_attempts or self.max_reconnect_attempts <= 0:
                logger.info(f"Attempting to reconnect (attempt {self.reconnect_attempt})...")
                time.sleep(self.reconnect_interval)
                self._connect_and_listen()
            else:
                logger.error(f"Exceeded maximum reconnection attempts ({self.max_reconnect_attempts}). Giving up.")

    def stop(self):
        """
        Dừng kết nối SignalR
        """
        self.is_running = False

        if self.connection and self.connected:
            try:
                self.connection.stop()
                logger.info("SignalR connection stopped")
            except Exception as e:
                logger.error(f"Error stopping SignalR connection: {str(e)}")

        self.connected = False