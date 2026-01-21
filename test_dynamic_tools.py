#!/usr/bin/env python3
"""Test dynamic tool generation from swagger.json."""

import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent / "src"))
from uisp_api_mcp.swagger_tools import SwaggerParser

# Load swagger spec
swagger_path = Path(__file__).parent / "etc" / "swagger.json"

if swagger_path.exists():
    parser = SwaggerParser(swagger_path)
    
    # Get all GET endpoints
    endpoints = parser.get_all_get_endpoints()
    print(f"Found {len(endpoints)} GET endpoints in swagger.json\n")
    
    # Generate tools
    tools = parser.generate_all_tools()
    print(f"Generated {len(tools)} tools\n")
    
    # Show first 10 tools
    print("First 10 generated tools:")
    print("-" * 80)
    
    for i, (tool_name, (path, tool)) in enumerate(tools.items()):
        if i >= 10:
            break
            
        print(f"\nTool: {tool_name}")
        print(f"Path: {path}")
        print(f"Description: {tool['description']}")
        
        # Show parameters
        if tool['inputSchema'].get('properties'):
            print("Parameters:")
            for param_name, param_info in tool['inputSchema']['properties'].items():
                required = param_name in tool['inputSchema'].get('required', [])
                print(f"  - {param_name} ({'required' if required else 'optional'}): {param_info.get('description', 'No description')}")
    
    print("\n" + "-" * 80)
    print("\nTool name mapping examples:")
    print("- getNmsAccountLoginUbiquiti -> nms_account_login_ubiquiti")
    print("- getSites -> sites")
    print("- getDevices -> devices")
    
else:
    print(f"Error: swagger.json not found at {swagger_path}")