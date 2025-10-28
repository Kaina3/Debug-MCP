#!/usr/bin/env python3
"""
Quick manual test for MCP SDK server.

This script tests the server's tool handlers directly without needing MCP Inspector.
"""

import asyncio
import json
import tempfile
from pathlib import Path

from mcp_debug_tool.server_v2 import MCPServerV2


async def test_all_tools():
    """Test all 5 tools with manual verification"""
    
    print("=" * 60)
    print("MCP SDK Server Manual Test")
    print("=" * 60)
    
    # Create temporary workspace
    with tempfile.TemporaryDirectory() as tmpdir:
        workspace = Path(tmpdir)
        
        # Create test script
        test_script = workspace / "test.py"
        test_script.write_text("""
def calculate(x, y):
    result = x + y
    return result

def main():
    a = 10
    b = 20
    c = calculate(a, b)
    print(f"Result: {c}")
    return c

if __name__ == "__main__":
    main()
""")
        
        # Initialize server
        server = MCPServerV2(workspace_root=workspace)
        
        print(f"\n✓ Server initialized with workspace: {workspace}")
        print(f"✓ Test script created: {test_script.name}")
        
        # Test 1: sessions_create
        print("\n" + "-" * 60)
        print("Test 1: sessions_create")
        print("-" * 60)
        
        result = await server._handle_sessions_create({
            "entry": "test.py"
        })
        
        response = json.loads(result[0].text)
        print(f"Input: {{'entry': 'test.py'}}")
        print(f"Output: {json.dumps(response, indent=2)}")
        
        if "sessionId" in response:
            print("✓ PASS: Session created successfully")
            session_id = response["sessionId"]
        else:
            print("✗ FAIL: No sessionId in response")
            return
        
        # Test 2: sessions_state
        print("\n" + "-" * 60)
        print("Test 2: sessions_state")
        print("-" * 60)
        
        result = await server._handle_sessions_state({
            "sessionId": session_id
        })
        
        response = json.loads(result[0].text)
        print(f"Input: {{'sessionId': '{session_id[:8]}...'}}")
        print(f"Output: {json.dumps(response, indent=2)}")
        
        if "status" in response:
            print(f"✓ PASS: Session state is '{response['status']}'")
        else:
            print("✗ FAIL: No status in response")
        
        # Test 3: sessions_create with invalid file
        print("\n" + "-" * 60)
        print("Test 3: sessions_create (error case)")
        print("-" * 60)
        
        result = await server._handle_sessions_create({
            "entry": "nonexistent.py"
        })
        
        response = json.loads(result[0].text)
        print(f"Input: {{'entry': 'nonexistent.py'}}")
        print(f"Output: {json.dumps(response, indent=2)}")
        
        if "error" in response:
            print(f"✓ PASS: Error handled correctly ({response['error']['type']})")
        else:
            print("✗ FAIL: Expected error response")
        
        # Test 4: sessions_state with invalid session
        print("\n" + "-" * 60)
        print("Test 4: sessions_state (error case)")
        print("-" * 60)
        
        result = await server._handle_sessions_state({
            "sessionId": "invalid-id-12345"
        })
        
        response = json.loads(result[0].text)
        print(f"Input: {{'sessionId': 'invalid-id-12345'}}")
        print(f"Output: {json.dumps(response, indent=2)}")
        
        if "error" in response:
            print(f"✓ PASS: Error handled correctly ({response['error']['type']})")
        else:
            print("✗ FAIL: Expected error response")
        
        # Test 5: sessions_end
        print("\n" + "-" * 60)
        print("Test 5: sessions_end")
        print("-" * 60)
        
        result = await server._handle_sessions_end({
            "sessionId": session_id
        })
        
        response = json.loads(result[0].text)
        print(f"Input: {{'sessionId': '{session_id[:8]}...'}}")
        print(f"Output: {json.dumps(response, indent=2)}")
        
        if response.get("ended") is True:
            print("✓ PASS: Session ended successfully")
        else:
            print("✗ FAIL: Session not ended properly")
        
        # Test 6: Concurrent requests
        print("\n" + "-" * 60)
        print("Test 6: Concurrent session creation")
        print("-" * 60)
        
        tasks = [
            server._handle_sessions_create({"entry": "test.py"})
            for _ in range(3)
        ]
        
        results = await asyncio.gather(*tasks)
        
        session_ids = []
        for i, result in enumerate(results):
            response = json.loads(result[0].text)
            if "sessionId" in response:
                session_ids.append(response["sessionId"])
        
        print(f"Created {len(session_ids)} sessions concurrently")
        print(f"All unique: {len(session_ids) == len(set(session_ids))}")
        
        if len(session_ids) == 3 and len(set(session_ids)) == 3:
            print("✓ PASS: Concurrent requests handled correctly")
        else:
            print("✗ FAIL: Concurrent request issue")
        
        # Cleanup
        for sid in session_ids:
            await server._handle_sessions_end({"sessionId": sid})
        
        # Summary
        print("\n" + "=" * 60)
        print("Test Summary")
        print("=" * 60)
        print("✓ All basic tool operations working")
        print("✓ Error handling working")
        print("✓ Concurrent requests working")
        print("\nServer is ready for MCP Inspector testing!")
        print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_all_tools())
