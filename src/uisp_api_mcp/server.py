"""UISP API MCP Server - dynamically generates tools from Swagger specification."""

import logging
import json
import yaml
import keyword
import builtins
from typing import Annotated, Optional, List, Union, Dict, Any
from pathlib import Path

from fastmcp import FastMCP
from pydantic import Field

from uisp_api_mcp.client import UISPClient
from uisp_api_mcp.settings import settings
from uisp_api_mcp.swagger_tools import SwaggerParser

logger = logging.getLogger(__name__)

# Create the MCP server
uisp_mcp = FastMCP(
    "UISP API MCP Server",
    dependencies=[
        "httpx>=0.27.0",
        "pydantic>=2.7.0",
        "pydantic-settings>=2.3.0",
    ],
)

# Load swagger spec and generate tools
# Look for files in the project's etc/ directory
etc_dir = Path(__file__).parent.parent.parent / "etc"
swagger_path = etc_dir / "swagger.json"
blacklist_path = etc_dir / "blacklist.yaml"
SWAGGER_TOOLS = {}

def load_blacklist_config(blacklist_path: Path) -> Dict[str, List[str]]:
    """Load blacklist configuration from YAML file."""
    if not blacklist_path.exists():
        return {"tags": [], "paths": [], "methods": []}
    
    try:
        with open(blacklist_path, 'r') as f:
            config = yaml.safe_load(f) or {}
            return {
                "tags": config.get("tags", []),
                "paths": config.get("paths", []),
                "methods": config.get("methods", [])
            }
    except Exception as e:
        logger.warning(f"Failed to load blacklist config: {e}")
        return {"tags": [], "paths": [], "methods": []}

try:
    if swagger_path.exists():
        # Load blacklist configuration if available
        blacklist_config = load_blacklist_config(blacklist_path)
        if blacklist_path.exists():
            logger.info(f"Loaded blacklist config from {blacklist_path}")
            logger.info(f"Blacklisted tags: {blacklist_config['tags']}")
            logger.info(f"Blacklisted paths: {len(blacklist_config['paths'])} patterns")
        else:
            logger.info("No blacklist.yaml found, loading all endpoints")
        
        # Parse swagger and generate tools
        parser = SwaggerParser(
            swagger_path,
            blacklist_tags=blacklist_config["tags"],
            blacklist_paths=blacklist_config["paths"],
            blacklist_methods=blacklist_config["methods"]
        )
        SWAGGER_TOOLS = parser.generate_all_tools()
        logger.info(f"Loaded {len(SWAGGER_TOOLS)} tools from swagger.json")
    else:
        logger.warning(f"swagger.json not found at {swagger_path}")
        logger.warning("Running with limited functionality - only list_available_endpoints tool will be available")
except Exception as e:
    logger.error(f"Error loading swagger.json: {e}")
    logger.warning("Running with limited functionality - only list_available_endpoints tool will be available")

# Python reserved words and built-ins that need escaping
# Get these dynamically from Python itself
PYTHON_RESERVED = set(keyword.kwlist) | set(dir(builtins))

# Only create dynamic tools if we successfully loaded swagger
if SWAGGER_TOOLS:
    # Dynamically create tool functions for each endpoint
    for tool_name, (path, tool) in SWAGGER_TOOLS.items():
        # Store path parameter info with the tool
        path_params = set()
        query_params = set()
        http_method = tool.get('method', 'GET')  # Default to GET for backward compatibility
        
        # Get path/query parameter info from tool definition
        if 'path_params' in tool:
            path_params = set(tool['path_params'])
            query_params = set(tool.get('query_params', []))
        else:
            # Fallback: detect path params from the path pattern
            import re
            path_params = set(re.findall(r'\{(\w+)\}', path))
            # Assume all others are query params
            if 'properties' in tool["inputSchema"]:
                all_params = set(tool["inputSchema"]['properties'].keys())
                query_params = all_params - path_params
        
        async def make_api_call(path=path, path_params=path_params, method=http_method, **kwargs):
            """Make API call to UISP endpoint."""
            try:
                async with UISPClient() as client:
                    # Substitute path parameters
                    actual_path = path
                    for param in path_params:
                        if param in kwargs and kwargs[param] is not None:
                            actual_path = actual_path.replace(f'{{{param}}}', str(kwargs[param]))
                    
                    # Extract query parameters from kwargs
                    params = {}
                    for key, value in kwargs.items():
                        if key not in path_params and value is not None:
                            # Handle string booleans from MCP client - convert to actual booleans
                            # so httpx can properly serialize them
                            if isinstance(value, str) and value.lower() in ['true', 'false']:
                                params[key] = value.lower() == 'true'
                            # Pass through actual booleans - httpx will convert to lowercase strings
                            elif isinstance(value, bool):
                                params[key] = value
                            # Lists are handled properly by httpx
                            elif isinstance(value, list):
                                params[key] = value
                            else:
                                params[key] = value
                    
                    # Make the request using the appropriate method
                    if method == 'GET':
                        result = await client.get(actual_path, params=params)
                    elif method in ['POST', 'PUT', 'DELETE', 'PATCH']:
                        raise NotImplementedError(f"{method} method is not yet implemented")
                    else:
                        raise ValueError(f"Unsupported HTTP method: {method}")
                    return result
            except Exception as e:
                # Extract error details if available
                error_msg = str(e)
                if hasattr(e, 'status_code'):
                    error_msg = f"HTTP {e.status_code}: {error_msg}"
                if hasattr(e, 'response_data') and e.response_data:
                    details = e.response_data.get('message', e.response_data.get('error', ''))
                    if details:
                        error_msg += f" - {details}"
                raise Exception(error_msg)
        
        # Register the tool with FastMCP
        # Create a unique function for each tool to avoid closure issues
        def create_tool_function(tool_path, tool_def, path_params, http_method):
            # Create a function signature based on the tool's parameters
            params = []
            annotations = {}
            
            if 'properties' in tool_def["inputSchema"]:
                for param_name, param_info in tool_def["inputSchema"]['properties'].items():
                    # We need to escape Python keywords because we're generating actual Python functions
                    # with exec(). The MCP client will still use the original names (without underscore)
                    # when calling the tool - we map them back in the kwargs dict
                    safe_param_name = param_name + "_" if param_name in PYTHON_RESERVED else param_name
                    
                    param_type = Any  # Default type
                    
                    # Handle Pydantic-generated schemas with anyOf
                    if 'anyOf' in param_info:
                        # Extract the actual type from anyOf array
                        for option in param_info['anyOf']:
                            if option.get('type') == 'string':
                                param_type = str
                                break
                            elif option.get('type') == 'number':
                                param_type = float
                                break
                            elif option.get('type') == 'integer':
                                param_type = int
                                break
                            elif option.get('type') == 'boolean':
                                # Accept both bool and str to handle MCP string booleans
                                param_type = Union[bool, str]
                                break
                            elif option.get('type') == 'array':
                                # Check if items type is specified
                                items = option.get('items', {})
                                if items.get('type') == 'string':
                                    param_type = List[str]
                                elif items.get('type') == 'integer':
                                    param_type = List[int]
                                elif items.get('type') == 'number':
                                    param_type = List[float]
                                else:
                                    param_type = List[Any]
                                break
                    # Handle direct type specification (for required fields)
                    elif param_info.get('type') == 'string':
                        param_type = str
                    elif param_info.get('type') == 'number':
                        param_type = float
                    elif param_info.get('type') == 'integer':
                        param_type = int
                    elif param_info.get('type') == 'boolean':
                        # Accept both bool and str to handle MCP string booleans
                        param_type = Union[bool, str]
                    elif param_info.get('type') == 'array':
                        items = param_info.get('items', {})
                        if items.get('type') == 'string':
                            param_type = List[str]
                        elif items.get('type') == 'integer':
                            param_type = List[int]
                        elif items.get('type') == 'number':
                            param_type = List[float]
                        else:
                            param_type = List[Any]
                    
                    # Check if optional
                    required = tool_def["inputSchema"].get('required', [])
                    if param_name not in required:
                        param_type = Optional[param_type]
                    
                    # Build parameter with annotation
                    annotations[safe_param_name] = Annotated[
                        param_type,
                        Field(
                            default=param_info.get('default', None if param_name not in required else ...),
                            description=param_info.get('description', '')
                        )
                    ]
                    params.append((param_name, safe_param_name))
            
            # Create function dynamically with proper signature
            # Sort parameters: required first, then optional
            required_params = []
            optional_params = []
            required_set = tool_def["inputSchema"].get('required', [])
            
            for original_name, safe_name in params:
                if original_name in required_set:
                    required_params.append((original_name, safe_name))
                else:
                    optional_params.append((original_name, safe_name))
            
            func_str = f"async def {tool_def['name']}("
            # Add required parameters first
            for original_name, safe_name in required_params:
                func_str += f"{safe_name}, "
            # Then optional parameters
            for original_name, safe_name in optional_params:
                func_str += f"{safe_name}=None, "
            func_str = func_str.rstrip(", ")
            func_str += "):\n"
            func_str += f'    """'
            func_str += tool_def["description"].replace('"""', '')
            func_str += '"""\n'
            func_str += f"    kwargs = {{"
            for original_name, safe_name in params:
                func_str += f"'{original_name}': {safe_name}, "
            func_str = func_str.rstrip(", ")
            func_str += "}\n"
            func_str += f"    return await make_api_call('{tool_path}', {path_params!r}, '{http_method}', **kwargs)"
            
            # Execute the function definition
            local_env = {'make_api_call': make_api_call, 'Annotated': Annotated, 'Field': Field, 'Optional': Optional, 'List': List, 'Any': Any, 'Union': Union}
            exec(func_str, local_env)
            tool_function = local_env[tool_def['name']]
            
            # Add annotations
            tool_function.__annotations__ = annotations
            
            return tool_function
        
        # Create and register the tool
        tool_func = create_tool_function(path, tool, path_params, http_method)
        uisp_mcp.tool(tool_func)
        
    logger.info(f"Registered {len(SWAGGER_TOOLS)} dynamic tools")