"""
Debugger controller using Python's bdb module.

Provides breakpoint management and execution control.
"""

import bdb
from pathlib import Path
from typing import Any

from .schemas import BreakpointResponse, ContinueResponse, ExecutionError, FrameInfo
from .utils import MAX_CONTAINER_ITEMS, MAX_DEPTH, format_traceback, safe_repr


class DebugController(bdb.Bdb):
    """
    Custom debugger based on bdb.

    Manages breakpoints and captures local variables when hit.
    """

    def __init__(self):
        super().__init__()
        self.target_breakpoint: tuple[str, int] | None = None
        self.breakpoint_hit = False
        self.current_frame = None
        self.current_locals: dict[str, Any] = {}
        self.execution_completed = False
        self.execution_error: dict[str, Any] | None = None
        self.globals_dict: dict[str, Any] = {}  # Persistent globals for continue
        self.script_code = None  # Compiled code for continue
        self.script_path: Path | None = None  # Script path for reference
        self.in_continue = False  # Flag to distinguish continue vs new run

    def user_line(self, frame):
        """Called when debugger stops at a line."""
        if not self.target_breakpoint:
            return

        # Normalize paths for comparison
        frame_file = Path(frame.f_code.co_filename).resolve()
        target_file = Path(self.target_breakpoint[0]).resolve()
        target_line = self.target_breakpoint[1]

        if frame_file == target_file and frame.f_lineno == target_line:
            self.breakpoint_hit = True
            self.current_frame = frame
            self.current_locals = self._capture_locals(frame)
            self.set_continue()  # Stop debugging after hit

    def user_return(self, frame, return_value):
        """Called when a function returns."""
        pass

    def user_exception(self, frame, exc_info):
        """Called when an exception occurs."""
        exc_type, exc_value, exc_tb = exc_info
        traceback_str = format_traceback(exc_type, exc_value, exc_tb, max_frames=10, max_length=2048)
        self.execution_error = ExecutionError(
            type=exc_type.__name__,
            message=str(exc_value),
            traceback=traceback_str,
        )
        self.set_continue()

    def _capture_locals(self, frame) -> dict[str, Any]:
        """
        Capture local variables from frame with safety limits.

        Args:
            frame: Python frame object

        Returns:
            Dictionary of variable name to safe representation
        """
        locals_dict = {}
        frame_locals = frame.f_locals

        for name, value in frame_locals.items():
            # Skip private/internal variables
            if name.startswith("__"):
                continue

            try:
                repr_str, is_truncated = safe_repr(value, depth=0, max_depth=MAX_DEPTH)
                locals_dict[name] = {
                    "type": type(value).__name__,
                    "repr": repr_str,
                    "isTruncated": is_truncated,
                }

                # Add size info for collections
                if hasattr(value, "__len__"):
                    try:
                        size = len(value)
                        locals_dict[name]["size"] = size
                        if size > MAX_CONTAINER_ITEMS:
                            locals_dict[name]["isTruncated"] = True
                    except Exception:
                        pass

            except Exception:
                locals_dict[name] = {
                    "type": "unknown",
                    "repr": "<capture failed>",
                    "isTruncated": True,
                }

        return locals_dict

    def _format_traceback(self, tb, max_frames: int = 10) -> str:
        """
        Format traceback with frame limit.

        Args:
            tb: Traceback object
            max_frames: Maximum number of frames to include

        Returns:
            Formatted traceback string
        """
        import traceback

        lines = traceback.format_tb(tb, limit=max_frames)
        return "".join(lines)

    def run_to_breakpoint(
        self, script_path: Path, file: str, line: int
    ) -> BreakpointResponse:
        """
        Run script to a specific breakpoint.

        Args:
            script_path: Path to Python script to execute
            file: File path for breakpoint (absolute)
            line: Line number for breakpoint (1-based)

        Returns:
            Response with breakpoint hit status and locals
        """
        # Reset state for new breakpoint
        self.breakpoint_hit = False
        self.current_frame = None
        self.current_locals = {}
        self.execution_completed = False
        self.execution_error = None

        # Set target breakpoint
        self.target_breakpoint = (str(file), line)

        # Only read and compile if this is the first run (globals empty)
        if not self.globals_dict:
            # Load script for the first time
            try:
                with open(script_path) as f:
                    code = f.read()

                # Compile code
                compiled = compile(code, str(script_path), "exec")
                self.script_code = compiled
                self.script_path = script_path

                # Initialize globals
                self.globals_dict = {
                    "__name__": "__main__",
                    "__file__": str(script_path),
                }

            except Exception as e:
                import sys
                traceback_str = format_traceback(type(e), e, sys.exc_info()[2], max_frames=10, max_length=2048)
                self.execution_error = ExecutionError(
                    type=type(e).__name__,
                    message=str(e),
                    traceback=traceback_str,
                )
                return self._build_breakpoint_response()

        # Run the script under debugger
        try:
            self.run(self.script_code, self.globals_dict)

            if not self.breakpoint_hit:
                self.execution_completed = True

        except Exception as e:
            import sys
            traceback_str = format_traceback(type(e), e, sys.exc_info()[2], max_frames=10, max_length=2048)
            self.execution_error = ExecutionError(
                type=type(e).__name__,
                message=str(e),
                traceback=traceback_str,
            )

        # Build response
        return self._build_breakpoint_response()

    def continue_execution(self, file: str, line: int) -> ContinueResponse:
        """
        Continue execution to next breakpoint within the same session.

        Args:
            file: File path for next breakpoint (absolute)
            line: Line number for next breakpoint (1-based)

        Returns:
            Response with hit status and locals at next breakpoint
        """
        if not self.globals_dict:
            return ContinueResponse(
                hit=False,
                completed=True,
                error=ExecutionError(
                    type="SessionError",
                    message="No active execution context. Run to breakpoint first.",
                ),
            )

        # Reset hit flag and locals but keep globals
        self.breakpoint_hit = False
        self.current_frame = None
        self.current_locals = {}
        self.execution_error = None

        # Set new target breakpoint
        self.target_breakpoint = (str(file), line)

        # Continue execution with stored code and globals
        try:
            # Reset debugger state to continue from where we left off
            self.reset()
            self.run(self.script_code, self.globals_dict)

            if not self.breakpoint_hit:
                self.execution_completed = True

        except Exception as e:
            import sys
            traceback_str = format_traceback(type(e), e, sys.exc_info()[2], max_frames=10, max_length=2048)
            self.execution_error = ExecutionError(
                type=type(e).__name__,
                message=str(e),
                traceback=traceback_str,
            )

        # Build response
        return self._build_continue_response()

    def _build_breakpoint_response(self) -> BreakpointResponse:
        """Build breakpoint response from current state."""
        frame_info = None
        if self.current_frame:
            frame_info = FrameInfo(
                file=self.current_frame.f_code.co_filename,
                line=self.current_frame.f_lineno,
            )

        return BreakpointResponse(
            hit=self.breakpoint_hit,
            frameInfo=frame_info,
            locals=self.current_locals if self.breakpoint_hit else None,
            completed=self.execution_completed,
            error=self.execution_error,
        )

    def _build_continue_response(self) -> ContinueResponse:
        """Build continue response from current state."""
        frame_info = None
        if self.current_frame:
            frame_info = FrameInfo(
                file=self.current_frame.f_code.co_filename,
                line=self.current_frame.f_lineno,
            )

        return ContinueResponse(
            hit=self.breakpoint_hit,
            completed=self.execution_completed,
            frameInfo=frame_info,
            locals=self.current_locals if self.breakpoint_hit else None,
            error=self.execution_error,
        )
