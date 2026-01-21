"""Dynamic tool generation from Swagger/OpenAPI specification."""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union
from functools import lru_cache

from typing import TypedDict
from pydantic import BaseModel, Field, create_model


class SwaggerParser:
    """Parse Swagger/OpenAPI spec and generate MCP tools."""
    
    def __init__(self, swagger_path: Path, 
                 blacklist_tags: Optional[List[str]] = None,
                 blacklist_paths: Optional[List[str]] = None,
                 blacklist_methods: Optional[List[str]] = None):
        """Initialize with path to swagger.json file.
        
        Args:
            swagger_path: Path to swagger.json file
            blacklist_tags: List of tags to exclude (e.g. ["Authorization", "Users"])
            blacklist_paths: List of path patterns to exclude (supports regex)
            blacklist_methods: List of HTTP methods to exclude (e.g. ["POST", "DELETE"])
        """
        self.swagger_path = swagger_path
        self._swagger_data: Optional[Dict[str, Any]] = None
        self._definitions: Dict[str, Any] = {}
        self.blacklist_tags = set(blacklist_tags or [])
        self.blacklist_paths = blacklist_paths or []
        self.blacklist_methods = set(blacklist_methods or [])
        
    @property
    def swagger_data(self) -> Dict[str, Any]:
        """Lazy load swagger data."""
        if self._swagger_data is None:
            with open(self.swagger_path, 'r') as f:
                self._swagger_data = json.load(f)
                self._definitions = self._swagger_data.get('definitions', {})
        return self._swagger_data
    
    def _is_blacklisted(self, path: str, method: str, operation: Dict[str, Any]) -> bool:
        """Check if an operation should be blacklisted.
        
        Args:
            path: API path (e.g. "/user/login")
            method: HTTP method (e.g. "POST")
            operation: Operation object from swagger spec
            
        Returns:
            True if operation should be excluded
        """
        # Check method blacklist
        if method in self.blacklist_methods:
            return True
            
        # Check tag blacklist
        operation_tags = set(operation.get('tags', []))
        if operation_tags & self.blacklist_tags:
            return True
            
        # Check path blacklist (supports regex)
        for pattern in self.blacklist_paths:
            try:
                if re.match(pattern, path):
                    return True
            except re.error:
                # If not a valid regex, try exact match
                if pattern == path:
                    return True
                    
        return False
    
    def get_all_endpoints(self) -> List[Tuple[str, str, Dict[str, Any]]]:
        """Extract all endpoints from swagger spec.
        
        Returns list of (path, method, operation) tuples.
        """
        endpoints = []
        paths = self.swagger_data.get('paths', {})
        
        for path, methods in paths.items():
            for method in ['get', 'post', 'put', 'delete', 'patch']:
                if method in methods:
                    operation = methods[method]
                    # Skip deprecated endpoints
                    if operation.get('deprecated', False):
                        continue
                    # Skip blacklisted endpoints
                    if self._is_blacklisted(path, method.upper(), operation):
                        continue
                    endpoints.append((path, method.upper(), operation))
                
        return endpoints
    
    def _sanitize_tool_name(self, operation_id: str, method: str) -> str:
        """Convert operationId to valid Python function name.
        
        Args:
            operation_id: Original operation ID from swagger
            method: HTTP method (GET, POST, etc.)
        """
        # Convert camelCase to snake_case
        name = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', operation_id)
        name = re.sub('([a-z0-9])([A-Z])', r'\1_\2', name).lower()
        
        # For GET methods, remove 'get_' prefix to keep backward compatibility
        if method == 'GET' and name.startswith('get_'):
            name = name[4:]
        # For other methods, keep the method prefix or add it
        elif method != 'GET':
            # Remove method prefix if it exists (to avoid duplication)
            method_prefix = method.lower() + '_'
            if name.startswith(method_prefix):
                name = name[len(method_prefix):]
            # Add method suffix for clarity
            name = f"{name}_{method.lower()}"
            
        # Handle special cases
        name = name.replace('__', '_')
        
        return name
    
    def _get_parameter_type(self, param: Dict[str, Any]) -> type:
        """Convert Swagger parameter type to Python type."""
        param_type = param.get('type', 'string')
        
        if param_type == 'string':
            return str
        elif param_type == 'number':
            return float
        elif param_type == 'integer':
            return int
        elif param_type == 'boolean':
            # Return Union[bool, str] to accept both boolean and string values
            # This handles MCP clients that send boolean values as strings
            return Union[bool, str]
        elif param_type == 'array':
            items_type = param.get('items', {}).get('type', 'string')
            if items_type == 'string':
                return List[str]
            elif items_type == 'number':
                return List[float]
            elif items_type == 'integer':
                return List[int]
            else:
                return List[Any]
        else:
            return Any
    
    def _create_parameter_model(self, operation: Dict[str, Any]) -> Tuple[type, Set[str]]:
        """Create Pydantic model for operation parameters."""
        parameters = operation.get('parameters', [])
        
        # Filter only query and path parameters
        relevant_params = [p for p in parameters if p.get('in') in ['query', 'path']]
        
        if not relevant_params:
            return None, set()
        
        fields = {}
        required_fields = set()
        
        for param in relevant_params:
            param_name = param['name']
            param_type = self._get_parameter_type(param)
            param_required = param.get('required', False)
            param_description = param.get('description', '')
            
            # Add enum values to description if present
            if 'enum' in param:
                enum_values = param['enum']
                if param_description:
                    param_description += " "
                param_description += f"(Available values: {', '.join(map(str, enum_values))})"
            # Check for enum in array items
            elif param.get('type') == 'array' and 'items' in param:
                items = param['items']
                if 'enum' in items:
                    enum_values = items['enum']
                    if param_description:
                        param_description += " "
                    param_description += f"(Available values: {', '.join(map(str, enum_values))})"
            
            # Handle default values
            default_value = param.get('default', ... if param_required else None)
            
            # Create field
            if param_required:
                fields[param_name] = (param_type, Field(description=param_description))
                required_fields.add(param_name)
            else:
                fields[param_name] = (Optional[param_type], Field(default=default_value, description=param_description))
        
        # Create dynamic model
        model_name = f"{operation.get('operationId', 'Unknown')}Params"
        param_model = create_model(model_name, **fields)
        
        return param_model, required_fields
    
    def generate_tool(self, path: str, method: str, operation: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Generate MCP Tool from Swagger operation.
        
        Args:
            path: API endpoint path
            method: HTTP method (GET, POST, etc.)
            operation: Operation definition from swagger
        """
        operation_id = operation.get('operationId')
        if not operation_id:
            return None
            
        tool_name = self._sanitize_tool_name(operation_id, method)
        summary = operation.get('summary', '')
        description = operation.get('description', summary)
        
        # Track path vs query parameters
        path_params = []
        query_params = []
        parameters = operation.get('parameters', [])
        for param in parameters:
            param_location = param.get('in', 'query')
            param_name = param['name']
            if param_location == 'path':
                path_params.append(param_name)
            elif param_location == 'query':
                query_params.append(param_name)
        
        # Create parameter model
        param_model, required_fields = self._create_parameter_model(operation)
        
        # Build input schema
        if param_model:
            schema = param_model.model_json_schema()
            # Ensure required fields are properly set
            if required_fields:
                schema['required'] = list(required_fields)
        else:
            schema = {
                "type": "object",
                "properties": {},
                "additionalProperties": False
            }
        
        tool_def = {
            "name": tool_name,
            "description": description or f"{method} {path}",
            "inputSchema": schema,
            "method": method  # Store method for server to use
        }
        
        # Store parameter location info (will be used by dynamic server)
        tool_def["path_params"] = path_params
        tool_def["query_params"] = query_params
        
        return tool_def
    
    def generate_all_tools(self) -> Dict[str, Tuple[str, Dict[str, Any]]]:
        """Generate all tools from all endpoints.
        
        Returns dict mapping tool_name to (path, tool).
        """
        tools = {}
        endpoints = self.get_all_endpoints()
        
        for path, method, operation in endpoints:
            tool = self.generate_tool(path, method, operation)
            if tool:
                # Store both path and tool for later use
                tools[tool["name"]] = (path, tool)
                
        return tools


@lru_cache(maxsize=1)
def load_swagger_tools(swagger_path: Path) -> Dict[str, Tuple[str, Dict[str, Any]]]:
    """Load and cache swagger tools."""
    parser = SwaggerParser(swagger_path)
    return parser.generate_all_tools()