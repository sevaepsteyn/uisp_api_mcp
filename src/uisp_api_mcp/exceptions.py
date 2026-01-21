"""UISP API exceptions."""

from typing import Optional, Dict, Any


class UISPAPIError(Exception):
    """Base exception for UISP API errors."""
    
    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        status_name: Optional[str] = None,
        request_id: Optional[str] = None,
        request_path: Optional[str] = None,
        response_data: Optional[Dict[str, Any]] = None,
    ):
        self.message = message
        self.status_code = status_code
        self.status_name = status_name
        self.request_id = request_id
        self.request_path = request_path
        self.response_data = response_data or {}
        
        # Build detailed error message
        error_parts = [message]
        if status_code:
            error_parts.append(f"Status: {status_code}")
        if status_name:
            error_parts.append(f"Status Name: {status_name}")
        if request_path:
            error_parts.append(f"Path: {request_path}")
        if request_id:
            error_parts.append(f"Request ID: {request_id}")
        
        super().__init__(" | ".join(error_parts))


class UISPAuthError(UISPAPIError):
    """Authentication error (401)."""
    pass


class UISPNotFoundError(UISPAPIError):
    """Resource not found error (404)."""
    pass


class UISPValidationError(UISPAPIError):
    """Validation error (400)."""
    pass


class UISPRateLimitError(UISPAPIError):
    """Rate limit exceeded error (429)."""
    pass


class UISPConnectionError(UISPAPIError):
    """Connection error."""
    pass


class UISPTimeoutError(UISPAPIError):
    """Request timeout error."""
    pass