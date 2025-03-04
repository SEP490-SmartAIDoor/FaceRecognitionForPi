# access_logger.py
import os
import csv
import time
import datetime
from enum import Enum
import json
import platform
import threading
import sys


class AccessLogType(Enum):
    """Types of access log entries"""
    ENTRY = 1
    EXIT = 2
    DENIED = 3
    ERROR = 4


class AccessLogger:
    """
    Service to log access events both locally and to the API
    """

    def __init__(self, api_service=None, log_to_api=True):
        """
        Initialize the access logger

        Args:
            api_service: API service for logging to backend (optional)
            log_to_api (bool): Whether to log to API
        """
        self.api_service = api_service
        self.log_to_api = log_to_api

        # Create logs directory if it doesn't exist
        self.log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs')
        os.makedirs(self.log_dir, exist_ok=True)

        # Initialize local log file
        self.log_file = os.path.join(
            self.log_dir,
            f"access_log_{datetime.datetime.now().strftime('%Y-%m-%d')}.csv"
        )

        # Create log file with headers if it doesn't exist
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

    def log_access(self, employee_id, employee_name=None, log_type=AccessLogType.ENTRY,
                   success=True, message="", async_log=True):
        """
        Log an access event

        Args:
            employee_id (str): Employee ID
            employee_name (str): Employee name
            log_type (AccessLogType): Type of log entry
            success (bool): Whether the access was successful
            message (str): Additional message
            async_log (bool): Whether to log asynchronously
        """
        if async_log:
            # Start a new thread to handle logging
            thread = threading.Thread(
                target=self._log_access_internal,
                args=(employee_id, employee_name, log_type, success, message)
            )
            thread.daemon = True
            thread.start()
        else:
            self._log_access_internal(employee_id, employee_name, log_type, success, message)

    def _log_access_internal(self, employee_id, employee_name, log_type, success, message):
        """Internal method to log access events"""
        timestamp = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        system_info = f"{platform.system()} {platform.machine()}"

        # Ensure ASCII only for log messages to avoid encoding problems
        if message:
            # Replace non-ASCII characters or use transliteration
            try:
                message = message.encode('ascii', 'replace').decode('ascii')
            except:
                message = "Message contains non-ASCII characters"

        # Log to local file
        try:
            with open(self.log_file, 'a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow([
                    timestamp,
                    employee_id,
                    employee_name or "Unknown",
                    log_type.name if hasattr(log_type, 'name') else str(log_type),
                    "Yes" if success else "No",
                    message,
                    system_info
                ])

            print(f"[INFO] Access log entry created: {employee_name or employee_id}, {log_type}")
        except Exception as e:
            print(f"[ERROR] Failed to write to local log file: {str(e)}")

            # Fallback to simple console logging
            print(f"[LOG] {timestamp} - {employee_id} - {log_type} - {'Success' if success else 'Failed'} - {message}")

        # Log to API if enabled
        if self.log_to_api and self.api_service:
            try:
                # API logging would be implemented here
                # This is a placeholder for the actual API call
                print(f"[INFO] Logging to API: {employee_id}, {log_type}")
                # Implement API logging when the endpoint is available
                pass
            except Exception as e:
                print(f"[ERROR] Failed to log to API: {str(e)}")