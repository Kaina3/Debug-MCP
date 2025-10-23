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


class DebugRunner:
    """
    Subprocess runner for debug sessions.

    Receives commands via IPC and executes them in isolation.
    """

    def __init__(self, conn: Connection, workspace_root: Path):
        self.conn = conn
        self.workspace_root = workspace_root
        self.debugger = DebugController()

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

            # Send response
            self.conn.send({"status": "success", "data": response.model_dump()})

        except Exception as e:
            self._send_error(f"Breakpoint error: {type(e).__name__}: {e}")

    def _handle_continue(self, message: dict[str, Any]) -> None:
        """
        Handle continue command.

        Args:
            message: Command message with file and line for next breakpoint
        """
        try:
            file = message.get("file")
            line = message.get("line")

            if not file or not line:
                self._send_error("Continue requires file and line parameters")
                return

            response = self.debugger.continue_execution(file, line)
            self.conn.send({"status": "success", "data": response.model_dump()})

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
