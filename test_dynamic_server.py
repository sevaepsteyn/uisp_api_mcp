#!/usr/bin/env python3
"""Test the dynamic server by checking available tools."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from uisp_api_mcp.server_dynamic import uisp_mcp

async def main():
    """List all available tools."""
    # Get all registered tools
    tools = uisp_mcp._tools
    
    print(f"Total tools registered: {len(tools)}")
    print("\nFirst 20 tools:")
    print("-" * 80)
    
    for i, (name, tool_info) in enumerate(tools.items()):
        if i >= 20:
            break
        print(f"{i+1}. {name}")
        if hasattr(tool_info, 'description'):
            print(f"   {tool_info.description}")
        elif hasattr(tool_info, '__doc__'):
            print(f"   {tool_info.__doc__}")
    
    print("\n" + "-" * 80)
    print("\nSample tool categories:")
    
    # Group by prefix
    categories = {}
    for name in tools.keys():
        prefix = name.split('_')[0] if '_' in name else name
        if prefix not in categories:
            categories[prefix] = []
        categories[prefix].append(name)
    
    for category, tool_names in sorted(categories.items())[:10]:
        print(f"\n{category}: {len(tool_names)} tools")
        print(f"  Examples: {', '.join(tool_names[:3])}")

if __name__ == "__main__":
    asyncio.run(main())