"""Main entry point for UISP API MCP server."""

import logging
import sys

from uisp_api_mcp.server import uisp_mcp
from uisp_api_mcp.settings import settings


def setup_logging():
    """Configure logging based on settings."""
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
    
    # Configure root logger
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    
    # Reduce noise from httpx
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def main():
    """Run the UISP API MCP server."""
    setup_logging()
    
    logger = logging.getLogger(__name__)
    logger.info("Starting UISP API MCP Server")
    logger.info(f"UISP Base URL: {settings.uisp_base_url}")
    logger.info(f"API Token configured: {'Yes' if settings.uisp_api_token else 'No'}")
    logger.info(f"API Timeout: {settings.api_timeout}s")
    logger.info(f"Retry Attempts: {settings.api_retry_attempts}")
    logger.info("Loading all GET endpoints from swagger.json...")
    
    try:
        uisp_mcp.run()
    except KeyboardInterrupt:
        logger.info("Server stopped by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Server error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()