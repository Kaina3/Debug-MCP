#!/usr/bin/env python3
"""
Test that stdout/stderr from debugged scripts is properly captured.

Usage:
    uv run python tests/manual_stdout_test.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from mcp_debug_tool.sessions import SessionManager
from mcp_debug_tool.schemas import StartSessionRequest, BreakpointRequest


def main():
    print("=== Testing stdout/stderr Capture ===\n")
    
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        
        # Create test script with lots of output
        test_script = tmp_path / "noisy_script.py"
        test_script.write_text("""
print("=" * 50)
print("Script starting...")
print("=" * 50)

x = 10
print(f"x = {x}")

y = 20
print(f"y = {y}")

z = x + y
print(f"z = {z}")
print("=" * 50)
print("Script complete!")
""")
        
        print(f"Test script: {test_script}")
        print("This script has many print() statements.\n")
        
        manager = SessionManager(tmp_path)
        
        create_req = StartSessionRequest(entry="noisy_script.py", pythonPath=sys.executable)
        create_resp = manager.create_session(create_req)
        session_id = create_resp.sessionId
        
        print(f"Session created: {session_id}\n")
        
        # Set breakpoint at line with z calculation
        bp_req = BreakpointRequest(file="noisy_script.py", line=12)
        print(f"Running to breakpoint at line 12...")
        
        bp_resp = manager.run_to_breakpoint(session_id, bp_req)
        
        if bp_resp.hit:
            print("✓ Breakpoint hit successfully!")
            print(f"  Locals captured: {list(bp_resp.locals.keys())}")
            print(f"  z = {bp_resp.locals.get('z', {}).get('repr', 'N/A')}")
            print("\n✓ JSON protocol was NOT corrupted by print statements!")
        elif bp_resp.error:
            print(f"✗ Error: {bp_resp.error.type}")
            print(f"  Message: {bp_resp.error.message}")
            if bp_resp.error.traceback:
                print(f"  Traceback:\n{bp_resp.error.traceback}")
        else:
            print("✗ Breakpoint not hit (script may have completed)")
        
        manager.end_session(session_id)
        
        print("\n=== Test completed ===")


if __name__ == "__main__":
    main()
