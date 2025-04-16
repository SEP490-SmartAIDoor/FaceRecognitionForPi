# api_service.py
import os
from enum import IntEnum
from typing import List

import requests

from config_loader import Config as config


class EmployeeStatus(IntEnum):
    Inactive = 0
    Active = 1


class EmployeePosition(IntEnum):
    Staff = 0
    Manager = 1
    Director = 2


class APIResponse:
    def __init__(self, success=False, data=None, message=""):
        self.success = success
        self.data = data
        self.message = message


class EmployeeDetailResponse:
    def __init__(self,
                 id: str,
                 companyId: str,
                 employeeName: str,
                 employeeEmail: str,
                 employeeLoginCode: str,
                 phoneNumber: str,
                 status: int,
                 position: int,
                 employeeFaces: List = None,
                 employeeSchedules: List = None,
                 accessLogs: List = None):
        self.Id = id
        self.CompanyId = companyId
        self.employeeName = employeeName  # Keep camelCase for backward compatibility
        self.EmployeeEmail = employeeEmail
        self.EmployeeLoginCode = employeeLoginCode
        self.PhoneNumber = phoneNumber
        self.Status = status  # Use as enum: EmployeeStatus.Active = 1
        self.Position = position
        self.EmployeeFaces = employeeFaces or []
        self.EmployeeSchedules = employeeSchedules or []
        self.AccessLogs = accessLogs or []


class APIService:
    def __init__(self, base_url, timeout=10):
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }

    def fetch_employee_by_id(self, employee_id) -> APIResponse:
        """
        Fetch employee information from the API by ID
        """
        try:
            url = f"{self.base_url}/api/employees/{employee_id}"
            response = requests.get(url, headers=self.headers, timeout=self.timeout)

            if response.status_code == 200:
                data = response.json()

                if data.get('success', False):
                    # Parse the data according to EmployeeDetailResponse structure
                    employee_data = data.get('data', {})
                    if employee_data:
                        employee_detail = EmployeeDetailResponse(
                            id=employee_data.get('id', ''),
                            companyId=employee_data.get('companyId', ''),
                            employeeName=employee_data.get('employeeName', ''),
                            employeeEmail=employee_data.get('employeeEmail', ''),
                            employeeLoginCode=employee_data.get('employeeLoginCode', ''),
                            phoneNumber=employee_data.get('phoneNumber', ''),
                            status=employee_data.get('status', 0),
                            position=employee_data.get('position', 0),
                            employeeFaces=employee_data.get('employeeFaces', []),
                            employeeSchedules=employee_data.get('employeeSchedules', []),
                            accessLogs=employee_data.get('accessLogs', [])
                        )
                        return APIResponse(True, employee_detail, "Success")
                    else:
                        return APIResponse(False, None, "No employee data in response")
                else:
                    return APIResponse(False, None, data.get('message', 'Unknown error'))
            else:
                return APIResponse(False, None, f"HTTP Error: {response.status_code}")

        except requests.exceptions.Timeout:
            return APIResponse(False, None, "API request timed out")
        except requests.exceptions.ConnectionError:
            return APIResponse(False, None, "Connection error, check API server")
        except Exception as e:
            return APIResponse(False, None, f"Error: {str(e)}")

    def check_employee_access(self, access_request) -> APIResponse:
        """
        Check employee access permissions through the API

        Args:
            access_request: Dictionary with employeeId, gateId, and accessType

        Returns:
            APIResponse with access check results
        """
        try:
            url = f"{self.base_url}/api/employees/check-access"

            print(f"[DEBUG] Sending request to {url}")
            print(f"[DEBUG] Request headers: {self.headers}")
            print(f"[DEBUG] Request data: {access_request}")

            response = requests.post(
                url,
                headers=self.headers,
                json=access_request,
                timeout=self.timeout
            )

            if response.status_code == 200:
                data = response.json()
                print(f"[DEBUG] data response: {data}")

                if data.get('success', False):
                    # Parse the employee access response
                    access_data = data.get('data', {})
                    if access_data:
                        return APIResponse(True, access_data, "Success")
                    else:
                        return APIResponse(False, None, "No access data in response")
                else:
                    return APIResponse(False, None, data.get('message', 'Access denied'))
            else:
                return APIResponse(False, None, f"HTTP Error: {response.status_code}")

        except requests.exceptions.Timeout:
            return APIResponse(False, None, "API request timed out")
        except requests.exceptions.ConnectionError:
            return APIResponse(False, None, "Connection error, check API server")
        except Exception as e:
            return APIResponse(False, None, f"Error: {str(e)}")

    def log_access(self, access_data) -> APIResponse:
        """
        Send access log to API
        """
        try:
            url = f"{self.base_url}/api/access-log"
            response = requests.post(
                url,
                headers=self.headers,
                json=access_data,
                timeout=self.timeout
            )

            if response.status_code in [200, 201]:
                data = response.json()
                return APIResponse(True, data.get('data'), "Log sent successfully")
            else:
                return APIResponse(False, None, f"HTTP Error: {response.status_code}")

        except Exception as e:
            return APIResponse(False, None, f"Error: {str(e)}")

    def download_model(self, model_id):
        """
        Download model from API using the given model_id.
        Returns a tuple (success, file_path, message).
        """
        try:
            url = f"{self.base_url}/api/models/download/{model_id}"
            print(f"[DEBUG] Downloading model from {url}")
            response = requests.get(url, headers=self.headers, timeout=self.timeout)
            if response.status_code == 200:
                # Xác định file name theo convention: model_id + '_model.pkl'
                file_name = f"{model_id}_model.pkl"
                # Đảm bảo thư mục models tồn tại
                if not os.path.exists(config.MODELS_DIRECTORY):
                    os.makedirs(config.MODELS_DIRECTORY)
                file_path = os.path.join(config.MODELS_DIRECTORY, file_name)
                # Lưu file model tải về
                with open(file_path, 'wb') as f:
                    f.write(response.content)
                print(f"[INFO] Model downloaded and saved to: {file_path}")
                return True, file_path, f"Model downloaded successfully."
            else:
                error_msg = f"HTTP Error: {response.status_code}"
                print(f"[ERROR] {error_msg}")
                return False, None, error_msg
        except Exception as e:
            error_msg = f"Exception occurred: {str(e)}"
            print(f"[ERROR] {error_msg}")
            return False, None, error_msg

def create_api_service_from_config(config):
    """
    Create APIService from configuration
    """
    if hasattr(config, 'API_BASE_URL') and config.API_BASE_URL:
        api_timeout = getattr(config, 'API_TIMEOUT', 10)
        return APIService(config.API_BASE_URL, api_timeout)
    return None