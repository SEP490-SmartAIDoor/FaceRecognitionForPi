import pika
import json
import threading
import time
import logging
from config_loader import Config as config

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

class RabbitMQListener:
    def __init__(self, exchange_name, exchange_type, model_update_callback):
        """
        exchange_name: Tên exchange, vd: "model.deployment.exchange".
        exchange_type: Kiểu exchange, vd: "fanout" (hoặc "topic" nếu cần).
        model_update_callback: Hàm callback khi nhận thông báo cập nhật model; sẽ nhận tham số model_path.
        """
        self.exchange_name = exchange_name
        self.exchange_type = exchange_type
        self.model_update_callback = model_update_callback
        # Tạo queue riêng cho thiết bị theo tên
        self.queue_name = f"{config.DEVICE_NAME}_model_deployment_queue"
        self.connection = None
        self.channel = None
        self.is_running = False
        self.thread = threading.Thread(target=self._start_consuming, daemon=True)

    def connect(self):
        credentials = pika.PlainCredentials(config.RABBITMQ_USERNAME, config.RABBITMQ_PASSWORD)
        parameters = pika.ConnectionParameters(
            host=config.RABBITMQ_HOSTNAME,
            port=config.RABBITMQ_PORT,
            credentials=credentials,
            connection_attempts=3,
            retry_delay=5
        )
        self.connection = pika.BlockingConnection(parameters)
        self.channel = self.connection.channel()

        # Khai báo exchange kiểu fanout
        self.channel.exchange_declare(
            exchange=self.exchange_name,
            exchange_type=self.exchange_type,
            durable=True
        )
        # Khai báo queue riêng cho thiết bị (durable, không auto-delete)
        self.channel.queue_declare(queue=self.queue_name, durable=True)
        # Bind queue vào exchange (với fanout, routing key có thể để trống)
        binding_key = "" if self.exchange_type == "fanout" else "model.deployment.*"
        self.channel.queue_bind(
            exchange=self.exchange_name,
            queue=self.queue_name,
            routing_key=binding_key
        )
        logger.info("Connected to RabbitMQ, exchange: '%s', queue: '%s'", self.exchange_name, self.queue_name)

    def start(self):
        """Bắt đầu thread xử lý message."""
        self.is_running = True
        self.thread.start()
        logger.info("RabbitMQ listener started.")

    def _start_consuming(self):
        """Vòng lặp tiêu thụ message từ queue riêng của thiết bị."""
        while self.is_running:
            try:
                self.connect()
                # Sử dụng phương thức consume với inactivity_timeout để tránh block vô hạn
                for method_frame, properties, body in self.channel.consume(self.queue_name, inactivity_timeout=1):
                    if not self.is_running:
                        break
                    if body:
                        try:
                            message = json.loads(body.decode("utf-8"))
                            company_id = message.get("CompanyId")
                            model_id = message.get("ModelId")
                            logger.info("Received message: CompanyId=%s, ModelId=%s", company_id, model_id)

                            # Kiểm tra CompanyId: nếu không khớp, không xử lý message (ACK luôn để xóa message)
                            if company_id != config.COMPANY_ID:
                                logger.info("Message not for this company (received: %s, expected: %s). Skipping.",
                                            company_id, config.COMPANY_ID)
                                self.channel.basic_ack(delivery_tag=method_frame.delivery_tag)
                                continue
                            else:
                                # Xây dựng đường dẫn model dựa vào model_id
                                model_path = f"{config.MODELS_DIRECTORY}/{model_id}_model.pkl"
                                self.model_update_callback(model_path)
                        except Exception as e:
                            logger.error("Error processing message: %s", e)
                        # ACK cho mọi message sau khi xử lý (cả khi khớp hoặc không khớp)
                        self.channel.basic_ack(delivery_tag=method_frame.delivery_tag)
            except Exception as e:
                logger.error("Error in RabbitMQ consuming loop: %s", e)
                time.sleep(5)
            finally:
                try:
                    if self.connection and not self.connection.is_closed:
                        self.connection.close()
                except Exception as close_error:
                    logger.error("Error closing RabbitMQ connection: %s", close_error)

    def stop(self):
        self.is_running = False
        if self.thread.is_alive():
            self.thread.join()
        logger.info("RabbitMQ listener stopped.")
