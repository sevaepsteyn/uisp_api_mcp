"""UISP API HTTP client."""

import asyncio
import logging
from typing import Dict, Any, Optional, List
from urllib.parse import urljoin

import httpx
from httpx import HTTPStatusError, TimeoutException, ConnectError

from uisp_api_mcp.settings import settings
from uisp_api_mcp.exceptions import (
    UISPAPIError,
    UISPAuthError,
    UISPConnectionError,
    UISPNotFoundError,
    UISPTimeoutError,
    UISPValidationError,
    UISPRateLimitError,
)

logger = logging.getLogger(__name__)


class UISPClient:
    """HTTP client for UISP API."""
    
    def __init__(self):
        """Initialize the UISP client."""
        self.base_url = settings.api_base_url
        self.headers = {
            "x-auth-token": settings.uisp_api_token,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        self._client: Optional[httpx.AsyncClient] = None
    
    async def __aenter__(self):
        """Async context manager entry."""
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers=self.headers,
            timeout=httpx.Timeout(settings.api_timeout),
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self._client:
            await self._client.aclose()
    
    def _build_url(self, path: str) -> str:
        """Build full URL from path."""
        # Remove leading slash if present
        if path.startswith("/"):
            path = path[1:]
        return urljoin(self.base_url + "/", path)
    
    def _handle_error_response(self, response: httpx.Response) -> None:
        """Handle error responses from the API."""
        try:
            error_data = response.json()
        except Exception:
            error_data = {}
        
        status_code = response.status_code
        message = error_data.get("error", error_data.get("message", f"HTTP {status_code} error"))
        status_name = error_data.get("statusName", "")
        request_id = error_data.get("requestId")
        request_path = error_data.get("requestPath")
        
        # Map status codes to specific exceptions
        if status_code == 401:
            raise UISPAuthError(
                message,
                status_code=status_code,
                status_name=status_name,
                request_id=request_id,
                request_path=request_path,
                response_data=error_data,
            )
        elif status_code == 404:
            raise UISPNotFoundError(
                message,
                status_code=status_code,
                status_name=status_name,
                request_id=request_id,
                request_path=request_path,
                response_data=error_data,
            )
        elif status_code == 400:
            raise UISPValidationError(
                message,
                status_code=status_code,
                status_name=status_name,
                request_id=request_id,
                request_path=request_path,
                response_data=error_data,
            )
        elif status_code == 429:
            raise UISPRateLimitError(
                message,
                status_code=status_code,
                status_name=status_name,
                request_id=request_id,
                request_path=request_path,
                response_data=error_data,
            )
        else:
            raise UISPAPIError(
                message,
                status_code=status_code,
                status_name=status_name,
                request_id=request_id,
                request_path=request_path,
                response_data=error_data,
            )
    
    async def _request_with_retry(
        self,
        method: str,
        path: str,
        **kwargs,
    ) -> httpx.Response:
        """Make HTTP request with retry logic."""
        if not self._client:
            raise UISPConnectionError("Client not initialized. Use async context manager.")
        
        url = self._build_url(path)
        last_error = None
        
        for attempt in range(settings.api_retry_attempts):
            try:
                logger.debug(f"Attempt {attempt + 1}: {method} {url}")
                response = await self._client.request(method, url, **kwargs)
                response.raise_for_status()
                return response
            
            except TimeoutException as e:
                last_error = UISPTimeoutError(f"Request timeout: {str(e)}")
                logger.warning(f"Timeout on attempt {attempt + 1}: {str(e)}")
            
            except ConnectError as e:
                last_error = UISPConnectionError(f"Connection failed: {str(e)}")
                logger.warning(f"Connection error on attempt {attempt + 1}: {str(e)}")
            
            except HTTPStatusError as e:
                # Don't retry on client errors (4xx)
                if e.response.status_code < 500:
                    self._handle_error_response(e.response)
                last_error = e
                logger.warning(f"HTTP error on attempt {attempt + 1}: {str(e)}")
            
            # Wait before retrying (except on last attempt)
            if attempt < settings.api_retry_attempts - 1:
                await asyncio.sleep(settings.api_retry_delay * (attempt + 1))
        
        # If we get here, all retries failed
        if isinstance(last_error, (UISPTimeoutError, UISPConnectionError)):
            raise last_error
        elif isinstance(last_error, HTTPStatusError):
            self._handle_error_response(last_error.response)
        else:
            raise UISPAPIError(f"Request failed after {settings.api_retry_attempts} attempts")
    
    async def get(
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Make GET request."""
        response = await self._request_with_retry("GET", path, params=params)
        return response.json()
    
    async def get_paginated(
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        max_items: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Get all items from a paginated endpoint."""
        if params is None:
            params = {}
        
        all_items = []
        page = 1
        count = params.get("count", settings.default_page_size)
        
        while True:
            page_params = {**params, "page": page, "count": count}
            response = await self.get(path, params=page_params)
            
            # Handle different pagination response formats
            if isinstance(response, list):
                # Direct list response
                items = response
                all_items.extend(items)
                
                # If we got less than requested, we're done
                if len(items) < count:
                    break
            else:
                # Object response with items
                items = response.get("items", response.get("data", []))
                all_items.extend(items)
                
                # Check if we've reached the desired number of items
                if max_items and len(all_items) >= max_items:
                    return all_items[:max_items]
                
                # Check if there are more pages
                total = response.get("total", response.get("totalCount", 0))
                if page * count >= total or not items:
                    break
            
            page += 1
        
        return all_items


# Global client instance
_client: Optional[UISPClient] = None


async def get_client() -> UISPClient:
    """Get or create the global UISP client."""
    global _client
    if _client is None:
        _client = UISPClient()
    return _client