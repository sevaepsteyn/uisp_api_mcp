"""Configuration settings for UISP API MCP server."""

from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, HttpUrl, field_validator


class Settings(BaseSettings):
    """Application settings."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    # UISP Controller settings
    uisp_base_url: HttpUrl = Field(
        ...,
        description="UISP base URL (e.g., https://your-uisp-instance.com)",
        alias="UISP_BASE_URL"
    )
    
    uisp_api_token: str = Field(
        ...,
        description="UISP API token for authentication",
        alias="UISP_API_TOKEN"
    )
    
    # API settings
    api_timeout: float = Field(
        30.0,
        description="API request timeout in seconds",
        alias="UISP_API_TIMEOUT"
    )
    
    api_retry_attempts: int = Field(
        3,
        description="Number of retry attempts for failed API requests",
        alias="UISP_API_RETRY_ATTEMPTS"
    )
    
    api_retry_delay: float = Field(
        1.0,
        description="Delay between retry attempts in seconds",
        alias="UISP_API_RETRY_DELAY"
    )
    
    # Default pagination settings
    default_page_size: int = Field(
        25,
        ge=1,
        le=200,
        description="Default page size for paginated requests",
        alias="UISP_DEFAULT_PAGE_SIZE"
    )
    
    # Logging settings
    log_level: str = Field(
        "INFO",
        description="Logging level",
        alias="UISP_LOG_LEVEL"
    )
    
    @field_validator("uisp_base_url", mode="before")
    @classmethod
    def validate_base_url(cls, v):
        """Ensure base URL ends without trailing slash."""
        if isinstance(v, str):
            return v.rstrip("/")
        return v
    
    @property
    def api_base_url(self) -> str:
        """Get the full API base URL."""
        return f"{self.uisp_base_url}/nms/api/v2.1"


# Global settings instance
settings = Settings()