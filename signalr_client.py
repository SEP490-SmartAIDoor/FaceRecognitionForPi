# signalr_client.py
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

    def _on_model_deployment(self, company_id, model_id):
        """
        Xử lý khi nhận được sự kiện triển khai model
        """
        logger.info(f"Received model deployment event for company: {company_id}, model: {model_id}")

        # Kiểm tra xem sự kiện có phải cho company của thiết bị này không
        if company_id != self.company_id:
            logger.info(f"Ignoring model deployment for different company: {company_id}")
            return

        try:
            # Gọi API để lấy thông tin chi tiết về model
            model_info = self._get_model_info(model_id)
            if not model_info:
                logger.error(f"Could not retrieve model info for model ID: {model_id}")
                return

            # Lấy đường dẫn model từ thông tin model
            model_path = model_info.get("modelPath")
            if not model_path:
                logger.error("No model path in model info")
                return

            logger.info(f"Deploying model from: {model_path}")

            # Tải và cập nhật model
            self._download_and_update_model(model_path)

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
            # Endpoint API để lấy thông tin model
            api_url = f"{config.API_BASE_URL}/api/models/{model_id}"

            # Gọi API
            response = requests.get(api_url, timeout=config.API_TIMEOUT)

            # Kiểm tra kết quả
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"API error getting model info: {response.status_code}, {response.text}")
                return None

        except Exception as e:
            logger.error(f"Error getting model info: {str(e)}")
            return None

    def _download_and_update_model(self, model_path):
        """
        Tải model từ đường dẫn và cập nhật vào hệ thống

        Args:
            model_path: Đường dẫn đến file model trên server
        """
        try:
            # Tạo tên file model local
            model_filename = os.path.basename(model_path)
            local_model_path = os.path.join(config.MODELS_DIRECTORY, model_filename)

            logger.info(f"Downloading model to: {local_model_path}")

            # Tải model từ server
            model_url = model_path
            if not model_url.startswith(('http://', 'https://')):
                model_url = f"{config.API_BASE_URL}/models/{model_path}"

            response = requests.get(model_url, timeout=60)  # Timeout dài hơn vì file model có thể lớn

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

            else:
                logger.error(f"Error downloading model: {response.status_code}, {response.text}")

        except Exception as e:
            logger.error(f"Error downloading and updating model: {str(e)}")

    def _update_config(self, model_path):
        """
        Cập nhật đường dẫn model trong cấu hình

        Args:
            model_path: Đường dẫn đến file model mới
        """
        try:
            # Tạo file trigger để thông báo cập nhật model
            trigger_path = os.path.join(os.path.dirname(model_path), "model_updated.trigger")
            with open(trigger_path, 'w') as f:
                f.write(f"{time.time()}")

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