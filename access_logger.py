import os
import csv
import time
import datetime
from enum import Enum
import platform
import threading
import queue

class AccessLogType(Enum):
    ENTRY = 1
    EXIT = 2
    DENIED = 3
    ERROR = 4

class AccessLogger:
    def __init__(self, api_service=None, log_to_api=True, flush_interval=5, batch_size=10):
        self.api_service = api_service
        self.log_to_api = log_to_api

        # Create logs directory if it doesn't exist
        self.log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs')
        os.makedirs(self.log_dir, exist_ok=True)

        self.log_file = os.path.join(
            self.log_dir,
            f"access_log_{datetime.datetime.now().strftime('%Y-%m-%d')}.csv"
        )

        if not os.path.exists(self.log_file):
            try:
                with open(self.log_file, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    writer.writerow([
                        'Timestamp',
                        'Employee ID',
                        'Employee Name',
                        'Log Type',
                        'Success',
                        'Message',
                        'System'
                    ])
            except Exception as e:
                print(f"[WARNING] Could not create log file: {e}")

        # Buffer settings
        self.log_buffer = []
        self.buffer_lock = threading.Lock()
        self.batch_size = batch_size
        self.flush_interval = flush_interval

        # Start background flushing thread
        self.running = True
        self.flush_thread = threading.Thread(target=self._flush_worker, daemon=True)
        self.flush_thread.start()

    def log_access(self, employee_id, employee_name=None, log_type=AccessLogType.ENTRY,
                   success=True, message="", async_log=True):
        log_entry = {
            "timestamp": datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "employee_id": employee_id,
            "employee_name": employee_name or "Unknown",
            "log_type": log_type.name if hasattr(log_type, 'name') else str(log_type),
            "success": "Yes" if success else "No",
            "message": self._clean_message(message),
            "system_info": f"{platform.system()} {platform.machine()}"
        }

        if async_log:
            with self.buffer_lock:
                self.log_buffer.append(log_entry)
        else:
            # Sync write immediately
            self._write_log_entry(log_entry)

    def _flush_worker(self):
        """Background thread to flush buffer to disk"""
        while self.running:
            try:
                time.sleep(self.flush_interval)
                self.flush_logs()
            except Exception as e:
                print(f"[ERROR] in flush worker: {e}")

    def flush_logs(self):
        """Flush log buffer to disk"""
        with self.buffer_lock:
            if not self.log_buffer:
                return

            try:
                with open(self.log_file, 'a', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    for entry in self.log_buffer:
                        writer.writerow([
                            entry["timestamp"],
                            entry["employee_id"],
                            entry["employee_name"],
                            entry["log_type"],
                            entry["success"],
                            entry["message"],
                            entry["system_info"]
                        ])
                print(f"[INFO] Flushed {len(self.log_buffer)} log entries to file.")
                self.log_buffer.clear()

            except Exception as e:
                print(f"[ERROR] Failed to flush logs: {e}")

    def _write_log_entry(self, entry):
        """Immediately write a single log entry"""
        try:
            with open(self.log_file, 'a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow([
                    entry["timestamp"],
                    entry["employee_id"],
                    entry["employee_name"],
                    entry["log_type"],
                    entry["success"],
                    entry["message"],
                    entry["system_info"]
                ])
        except Exception as e:
            print(f"[ERROR] Failed to write immediate log entry: {e}")

    def _clean_message(self, message):
        """Ensure ASCII only message"""
        try:
            return message.encode('ascii', 'replace').decode('ascii')
        except:
            return "Message encoding error"

    def stop(self):
        """Stop flushing thread and flush remaining logs"""
        self.running = False
        self.flush_logs()
