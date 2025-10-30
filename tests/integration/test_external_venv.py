"""
Integration test for debugging scripts with external virtual environments.

Tests that the debugger can import packages from the target workspace's venv.
"""

import sys
from pathlib import Path

import pytest

from mcp_debug_tool.runner import DebugRunner


def test_venv_site_packages_added_to_path(tmp_path):
    """Test that virtual environment's site-packages is added to sys.path."""
    # Create a fake workspace with .venv structure
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    
    venv_path = workspace / ".venv"
    venv_path.mkdir()
    
    lib_path = venv_path / "lib"
    lib_path.mkdir()
    
    python_path = lib_path / "python3.11"
    python_path.mkdir()
    
    site_packages = python_path / "site-packages"
    site_packages.mkdir()
    
    # Create a mock connection (we won't actually use it)
    from multiprocessing import Pipe
    parent_conn, child_conn = Pipe()
    
    # Save original sys.path
    original_path = sys.path.copy()
    
    try:
        # Initialize runner (should add site-packages to path)
        runner = DebugRunner(child_conn, workspace)
        
        # Check that site-packages was added
        assert str(site_packages) in sys.path
        
        # Check it's near the beginning (high priority)
        site_packages_index = sys.path.index(str(site_packages))
        assert site_packages_index < 5  # Should be in first few entries
        
    finally:
        # Restore original sys.path
        sys.path = original_path
        child_conn.close()
        parent_conn.close()


def test_multiple_venv_patterns(tmp_path):
    """Test that runner checks for multiple venv directory names."""
    # Test with "venv" instead of ".venv"
    workspace = tmp_path / "workspace2"
    workspace.mkdir()
    
    venv_path = workspace / "venv"  # Using "venv" not ".venv"
    venv_path.mkdir()
    
    lib_path = venv_path / "lib"
    lib_path.mkdir()
    
    python_path = lib_path / "python3.11"
    python_path.mkdir()
    
    site_packages = python_path / "site-packages"
    site_packages.mkdir()
    
    from multiprocessing import Pipe
    parent_conn, child_conn = Pipe()
    
    original_path = sys.path.copy()
    
    try:
        runner = DebugRunner(child_conn, workspace)
        assert str(site_packages) in sys.path
        
    finally:
        sys.path = original_path
        child_conn.close()
        parent_conn.close()


def test_no_venv_no_error(tmp_path):
    """Test that runner doesn't fail if no venv exists."""
    workspace = tmp_path / "workspace_no_venv"
    workspace.mkdir()
    
    from multiprocessing import Pipe
    parent_conn, child_conn = Pipe()
    
    try:
        # Should not raise any error
        runner = DebugRunner(child_conn, workspace)
        assert runner is not None
        
    finally:
        child_conn.close()
        parent_conn.close()
