#!/usr/bin/env python3
"""Fix test files to use correct create_session API."""

import re
from pathlib import Path

# Files to fix
test_files = [
    "tests/integration/test_performance.py",
    "tests/integration/test_edge_cases.py",
    "tests/integration/test_multi_breakpoint_scenarios.py",
]

# Pattern to match and replace
pattern = r'session_id = manager\.create_session\(entry=script\)'
replacement = '''response = manager.create_session(StartSessionRequest(entry=str(script)))
        session_id = response.sessionId'''

for file_path in test_files:
    path = Path(file_path)
    if not path.exists():
        print(f"Skipping {file_path} (not found)")
        continue
    
    content = path.read_text()
    
    # Check if StartSessionRequest is imported
    if "from mcp_debug_tool.schemas import" in content and "StartSessionRequest" not in content:
        # Add StartSessionRequest to imports
        content = content.replace(
            "from mcp_debug_tool.schemas import BreakpointRequest",
            "from mcp_debug_tool.schemas import BreakpointRequest, StartSessionRequest"
        )
    
    # Replace the pattern
    new_content = re.sub(pattern, replacement, content)
    
    if new_content != content:
        path.write_text(new_content)
        print(f"✓ Fixed {file_path}")
    else:
        print(f"- No changes needed in {file_path}")

print("\nDone!")
