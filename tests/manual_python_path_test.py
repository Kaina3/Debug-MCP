#!/usr/bin/env python3
"""
Quick test to verify pythonPath support works correctly.

Usage:
    uv run python tests/manual_python_path_test.py
"""

import sys
import subprocess
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from mcp_debug_tool.sessions import SessionManager
from mcp_debug_tool.schemas import StartSessionRequest, BreakpointRequest


def main():
    """Test pythonPath support with current Python."""
    
    print("=== Testing pythonPath Support ===\n")
    
    # Create temporary test directory
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        
        # Create a test script
        test_script = tmp_path / "test.py"
        test_script.write_text("""
import sys
print(f"Running with Python: {sys.executable}")
print(f"Version: {sys.version}")

x = 10
y = 20
z = x + y
print(f"Result: {z}")
""")
        
        print(f"Test script: {test_script}")
        print(f"Workspace: {tmp_path}\n")
        
        # Test 1: Default (current Python)
        print("Test 1: Using default Python")
        print(f"Expected: {sys.executable}\n")
        
        manager = SessionManager(tmp_path)
        
        create_req = StartSessionRequest(entry="test.py", pythonPath=sys.executable)
        create_resp = manager.create_session(create_req)
        session_id = create_resp.sessionId
        
        print(f"Session created: {session_id}")
        
        bp_req = BreakpointRequest(file="test.py", line=7)
        bp_resp = manager.run_to_breakpoint(session_id, bp_req)
        
        if bp_resp.hit:
            print("✓ Breakpoint hit!")
            print(f"  Locals: {list(bp_resp.locals.keys())}")
            print(f"  z = {bp_resp.locals.get('z', {}).get('repr', 'N/A')}")
        elif bp_resp.error:
            print(f"✗ Error: {bp_resp.error.type}: {bp_resp.error.message}")
            if bp_resp.error.traceback:
                print(f"  Traceback:\n{bp_resp.error.traceback}")
        else:
            print("✗ Breakpoint not hit")
        
        manager.end_session(session_id)
        print()
        
        # Test 2: Explicit pythonPath
        print("Test 2: Using explicit pythonPath")
        print(f"Using: {sys.executable}\n")
        
        create_req = StartSessionRequest(
            entry="test.py",
            pythonPath=sys.executable
        )
        create_resp = manager.create_session(create_req)
        session_id = create_resp.sessionId
        
        print(f"Session created: {session_id}")
        
        bp_req = BreakpointRequest(file="test.py", line=7)
        bp_resp = manager.run_to_breakpoint(session_id, bp_req)
        
        if bp_resp.hit:
            print("✓ Breakpoint hit!")
            print(f"  Locals: {list(bp_resp.locals.keys())}")
        elif bp_resp.error:
            print(f"✗ Error: {bp_resp.error.type}: {bp_resp.error.message}")
            if bp_resp.error.traceback:
                print(f"  Traceback:\n{bp_resp.error.traceback}")
        else:
            print("✗ Breakpoint not hit")
        
        manager.end_session(session_id)
        print()
        
        # Test 3: Try alternative Python if available
        print("Test 3: Checking for alternative Python versions")
        
        alternatives = []
        for cmd in ["python3", "python3.11", "python3.10", "python3.12"]:
            try:
                result = subprocess.run(
                    ["which", cmd],
                    capture_output=True,
                    text=True,
                    timeout=1
                )
                if result.returncode == 0 and result.stdout.strip():
                    python_path = result.stdout.strip()
                    version_result = subprocess.run(
                        [python_path, "--version"],
                        capture_output=True,
                        text=True,
                        timeout=1
                    )
                    alternatives.append((python_path, version_result.stdout.strip()))
            except Exception:
                pass
        
        if alternatives:
            print(f"Found {len(alternatives)} Python version(s):")
            for path, version in alternatives:
                print(f"  - {version}: {path}")
        else:
            print("No alternative Python versions found")
        
        print("\n=== All tests completed ===")


if __name__ == "__main__":
    main()
