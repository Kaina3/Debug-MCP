"""
Runner subprocess entry point for isolated debug execution.

Handles IPC communication with parent process and executes debug sessions.
"""

import os
import sys
from multiprocessing.connection import Connection
from pathlib import Path
from typing import Any

from .debugger import DebugController
from .utils import DEFAULT_TIMEOUT_SECONDS


def _convert_paths_to_str(obj: Any) -> Any:
    """
    Recursively convert Path objects to strings in nested structures.
    
    Args:
        obj: Object to convert (dict, list, Path, or other)
    
    Returns:
        Object with all Paths converted to strings
    """
    if isinstance(obj, Path):
        # Use os.fspath() for safer conversion
        import os
        try:
            return os.fspath(obj)
        except (TypeError, AttributeError):
            # Fallback to manual path construction if object is broken
            try:
                # Try to access parts to reconstruct path
                if hasattr(obj, 'parts'):
                    return '/'.join(obj.parts) if obj.parts else ''
                elif hasattr(obj, '__fspath__'):
                    return obj.__fspath__()
                else:
                    return repr(obj)
            except Exception:
                return '<invalid path object>'
    elif isinstance(obj, dict):
        return {k: _convert_paths_to_str(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_convert_paths_to_str(item) for item in obj]
    elif isinstance(obj, tuple):
        return tuple(_convert_paths_to_str(item) for item in obj)
    else:
        return obj


class DebugRunner:
    """
    Subprocess runner for debug sessions.

    Receives commands via IPC and executes them in isolation.
    """

    def __init__(self, conn: Connection, workspace_root: Path):
        self.conn = conn
        self.workspace_root = workspace_root
        self.debugger = DebugController()
        self._setup_python_path(workspace_root)

    def _setup_python_path(self, workspace_root: Path) -> None:
        """
        Setup Python path to include workspace's virtual environment if it exists.
        
        This allows the debugger to import packages installed in the target
        project's virtual environment.
        
        Args:
            workspace_root: Root directory of the workspace being debugged
        """
        # Check for common virtual environment locations
        venv_paths = [
            workspace_root / ".venv",
            workspace_root / "venv",
            workspace_root / ".env",
        ]
        
        for venv_path in venv_paths:
            if venv_path.exists():
                # Find site-packages directory
                site_packages = None
                
                # Try common locations for site-packages
                lib_path = venv_path / "lib"
                if lib_path.exists():
                    for python_dir in lib_path.iterdir():
                        if python_dir.name.startswith("python"):
                            potential_site = python_dir / "site-packages"
                            if potential_site.exists():
                                site_packages = potential_site
                                break
                
                if site_packages:
                    # Add to Python path at the beginning so it takes precedence
                    site_packages_str = str(site_packages)
                    if site_packages_str not in sys.path:
                        sys.path.insert(0, site_packages_str)
                        # Also add to PYTHONPATH for subprocesses
                        python_path = os.environ.get("PYTHONPATH", "")
                        if python_path:
                            os.environ["PYTHONPATH"] = f"{site_packages_str}:{python_path}"
                        else:
                            os.environ["PYTHONPATH"] = site_packages_str
                    break


    def run(self) -> None:
        """Main runner loop - receives and processes commands."""
        try:
            while True:
                # Receive command from parent
                if not self.conn.poll(timeout=DEFAULT_TIMEOUT_SECONDS):
                    break

                message = self.conn.recv()
                command = message.get("command")

                if command == "run_to_breakpoint":
                    self._handle_run_to_breakpoint(message)
                elif command == "continue":
                    self._handle_continue(message)
                elif command == "terminate":
                    break
                else:
                    self._send_error(f"Unknown command: {command}")

        except Exception as e:
            self._send_error(f"Runner error: {type(e).__name__}: {e}")
        finally:
            self.conn.close()

    def _handle_run_to_breakpoint(self, message: dict[str, Any]) -> None:
        """
        Handle run_to_breakpoint command.

        Args:
            message: Command message with script_path, file, line
        """
        import json
        import traceback
        
        try:
            script_path = Path(message["script_path"])
            file = message["file"]
            line = message["line"]
            args = message.get("args", [])
            env = message.get("env", {})

            # Apply environment variables
            if env:
                os.environ.update(env)

            # Apply command-line arguments
            if args:
                sys.argv = [str(script_path)] + args

            # Lock working directory to workspace
            os.chdir(self.workspace_root)

            # Run debugger
            response = self.debugger.run_to_breakpoint(script_path, file, line)

            # Convert response to dict, using JSON serialization for safety
            try:
                # Use model_dump with mode='json' to ensure all objects are JSON-serializable
                response_data = response.model_dump(mode='json')
                response_data = _convert_paths_to_str(response_data)
            except Exception as e:
                # If model_dump fails, try to extract data manually
                print(f"DEBUG: model_dump failed: {type(e).__name__}: {e}", file=sys.stderr)
                traceback.print_exc(file=sys.stderr)
                raise

            # Send response
            self.conn.send({"status": "success", "data": response_data})

        except Exception as e:
            self._send_error(f"Breakpoint error: {type(e).__name__}: {e}")

    def _handle_continue(self, message: dict[str, Any]) -> None:
        """
        Handle continue command.

        Args:
            message: Command message with file and line for next breakpoint
        """
        import json
        import traceback
        
        try:
            file = message.get("file")
            line = message.get("line")

            if not file or not line:
                self._send_error("Continue requires file and line parameters")
                return

            # CRITICAL: continue_execution returns (response, new_debugger)
            # We MUST replace the old debugger with the new one
            response, new_debugger = self.debugger.continue_execution(file, line)
            self.debugger = new_debugger  # Replace with new instance
            
            # Convert response to dict, using JSON serialization for safety
            try:
                response_data = response.model_dump(mode='json')
                response_data = _convert_paths_to_str(response_data)
            except Exception as e:
                print(f"DEBUG: model_dump failed in continue: {type(e).__name__}: {e}", file=sys.stderr)
                traceback.print_exc(file=sys.stderr)
                raise
            
            self.conn.send({"status": "success", "data": response_data})

        except Exception as e:
            self._send_error(f"Continue error: {type(e).__name__}: {e}")

    def _send_error(self, error_message: str) -> None:
        """
        Send error response to parent.

        Args:
            error_message: Error description
        """
        self.conn.send({"status": "error", "message": error_message})


def runner_entry_point(conn: Connection, workspace_root: str) -> None:
    """
    Entry point for runner subprocess.

    Args:
        conn: IPC connection to parent
        workspace_root: Workspace root directory path
    """
    runner = DebugRunner(conn, Path(workspace_root))
    runner.run()
