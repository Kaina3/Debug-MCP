"""
Session manager for debug sessions.

Handles session lifecycle: creation, state tracking, and cleanup.
"""

import asyncio
import contextlib
import uuid
from datetime import datetime
from multiprocessing import Pipe, Process
from pathlib import Path

from .runner import runner_entry_point
from .schemas import (
    BreakpointRequest,
    BreakpointResponse,
    BreakpointTarget,
    EndSessionResponse,
    ExecutionError,
    SessionStateResponse,
    SessionStatus,
    SessionTimings,
    StartSessionRequest,
    StartSessionResponse,
)
from .utils import DEFAULT_TIMEOUT_SECONDS, Timer, resolve_workspace_path, validate_file_and_line


class DebugSession:
    """Represents an active debug session."""

    def __init__(
        self,
        session_id: str,
        entry: Path,
        args: list[str] | None = None,
        env: dict[str, str] | None = None,
        python_path: str | None = None,
    ):
        self.id = session_id
        self.entry = entry
        self.args = args or []
        self.env = env or {}
        self.python_path = python_path
        self.status = SessionStatus.IDLE
        self.created_at = datetime.now()
        self.updated_at = datetime.now()
        self.last_breakpoint: BreakpointTarget | None = None
        self.timings = SessionTimings()
        self.process: Process | None = None
        self.conn = None  # IPC connection

    def update_status(self, status: SessionStatus) -> None:
        """Update session status and timestamp."""
        self.status = status
        self.updated_at = datetime.now()

    def update_breakpoint(self, file: str, line: int) -> None:
        """Update last breakpoint information."""
        if self.last_breakpoint and self.last_breakpoint.file == file and self.last_breakpoint.line == line:
            self.last_breakpoint.hitCount += 1
        else:
            self.last_breakpoint = BreakpointTarget(file=file, line=line, hitCount=1)
        self.updated_at = datetime.now()

    def update_timings(self, last_run_ms: float) -> None:
        """Update timing information."""
        self.timings.lastRunMs = last_run_ms
        self.timings.totalCpuTimeMs += last_run_ms
        self.updated_at = datetime.now()

    def to_state_response(self) -> SessionStateResponse:
        """Convert to state response model."""
        return SessionStateResponse(
            status=self.status,
            lastBreakpoint=self.last_breakpoint,
            timings=self.timings,
        )


class SessionManager:
    """Manages multiple debug sessions."""

    def __init__(self, workspace_root: Path):
        self.workspace_root = workspace_root
        self.sessions: dict[str, DebugSession] = {}

    def create_session(self, request: StartSessionRequest) -> StartSessionResponse:
        """
        Create a new debug session.

        Args:
            request: Session creation request

        Returns:
            Response with new session ID

        Raises:
            ValueError: If entry path is invalid
            FileNotFoundError: If entry script doesn't exist
        """
        # Validate and resolve entry path
        entry_path = resolve_workspace_path(self.workspace_root, request.entry)
        if not entry_path.exists():
            raise FileNotFoundError(f"Entry script not found: {request.entry}")

        if not entry_path.is_file():
            raise ValueError(f"Entry path is not a file: {request.entry}")

        if entry_path.suffix != ".py":
            raise ValueError(f"Entry must be a Python file (.py): {request.entry}")

        # Validate Python path if provided
        if request.pythonPath:
            python_path = Path(request.pythonPath)
            if not python_path.exists():
                raise FileNotFoundError(f"Python interpreter not found: {request.pythonPath}")
            if not python_path.is_file():
                raise ValueError(f"Python path is not a file: {request.pythonPath}")

        # Generate session ID
        session_id = str(uuid.uuid4())

        # Create session
        session = DebugSession(
            session_id=session_id,
            entry=entry_path,
            args=request.args or [],
            env=request.env or {},
            python_path=request.pythonPath,
        )

        self.sessions[session_id] = session

        return StartSessionResponse(sessionId=session_id)

    def get_session(self, session_id: str) -> DebugSession:
        """
        Get session by ID.

        Args:
            session_id: Session ID

        Returns:
            Debug session

        Raises:
            KeyError: If session not found
        """
        if session_id not in self.sessions:
            raise KeyError(f"Session not found: {session_id}")
        return self.sessions[session_id]

    def get_state(self, session_id: str) -> SessionStateResponse:
        """
        Get current session state.

        Args:
            session_id: Session ID

        Returns:
            Current state response
        """
        session = self.get_session(session_id)
        return session.to_state_response()

    def end_session(self, session_id: str) -> EndSessionResponse:
        """
        End a debug session and clean up resources.

        Args:
            session_id: Session ID

        Returns:
            End confirmation response
        """
        session = self.get_session(session_id)

        # Clean up subprocess if running
        if session.process and session.process.is_alive():
            # Try graceful termination first
            if session.conn:
                try:
                    session.conn.send({"command": "terminate"})
                    session.conn.close()
                except Exception:
                    pass

            session.process.terminate()
            session.process.join(timeout=5)

            if session.process.is_alive():
                session.process.kill()
                session.process.join()

        # Update status
        session.update_status(SessionStatus.COMPLETED)

        # Remove from active sessions
        del self.sessions[session_id]

        return EndSessionResponse(ended=True)

    def run_to_breakpoint(
        self, session_id: str, request: BreakpointRequest
    ) -> BreakpointResponse:
        """
        Run session to a breakpoint and capture locals.

        Args:
            session_id: Session ID
            request: Breakpoint request with file and line

        Returns:
            Breakpoint response with locals

        Raises:
            KeyError: If session not found
            ValueError: If file/line is invalid
        """
        session = self.get_session(session_id)

        # Validate breakpoint location
        breakpoint_path = resolve_workspace_path(self.workspace_root, request.file)
        validate_file_and_line(breakpoint_path, request.line)

        # Start subprocess if not already running
        if not session.process or not session.process.is_alive():
            parent_conn, child_conn = Pipe()
            session.conn = parent_conn

            process = Process(
                target=runner_entry_point,
                args=(child_conn, str(self.workspace_root)),
            )
            process.start()
            session.process = process

        # Update status
        session.update_status(SessionStatus.RUNNING)

        # Send run_to_breakpoint command
        with Timer() as timer:
            try:
                command = {
                    "command": "run_to_breakpoint",
                    "script_path": str(session.entry),
                    "file": str(breakpoint_path),
                    "line": request.line,
                    "args": session.args,
                    "env": session.env,
                }
                session.conn.send(command)

                # Wait for response with timeout
                if session.conn.poll(timeout=DEFAULT_TIMEOUT_SECONDS):
                    response_data = session.conn.recv()

                    if response_data["status"] == "error":
                        session.update_status(SessionStatus.ERROR)
                        return BreakpointResponse(
                            hit=False,
                            completed=False,
                            error=ExecutionError(
                                type="ExecutionError",
                                message=response_data["message"],
                            ),
                        )

                    # Parse response
                    data = response_data["data"]
                    response = BreakpointResponse(**data)

                    # Update session state
                    if response.hit:
                        session.update_breakpoint(request.file, request.line)
                        session.update_status(SessionStatus.PAUSED)
                    elif response.completed:
                        session.update_status(SessionStatus.COMPLETED)
                    elif response.error:
                        session.update_status(SessionStatus.ERROR)

                    session.update_timings(timer.elapsed_ms)

                    return response

                else:
                    # Timeout
                    session.update_status(SessionStatus.ERROR)
                    return BreakpointResponse(
                        hit=False,
                        completed=False,
                        error=ExecutionError(
                            type="TimeoutError",
                            message=f"Execution timed out after {DEFAULT_TIMEOUT_SECONDS}s",
                        ),
                    )

            except Exception as e:
                session.update_status(SessionStatus.ERROR)
                return BreakpointResponse(
                    hit=False,
                    completed=False,
                    error=ExecutionError(
                        type=type(e).__name__,
                        message=str(e),
                    ),
                    )

    def continue_execution(
        self, session_id: str, request: BreakpointRequest
    ) -> BreakpointResponse:
        """
        Continue execution to next breakpoint within same session.

        Args:
            session_id: Session ID
            request: Breakpoint request with file and line

        Returns:
            Breakpoint response with locals at next breakpoint

        Raises:
            KeyError: If session not found
            ValueError: If file/line is invalid
        """
        session = self.get_session(session_id)

        # Validate breakpoint location
        breakpoint_path = resolve_workspace_path(self.workspace_root, request.file)
        validate_file_and_line(breakpoint_path, request.line)

        # Session must be paused (from previous breakpoint)
        if session.status != SessionStatus.PAUSED:
            return BreakpointResponse(
                hit=False,
                completed=False,
                error=ExecutionError(
                    type="InvalidStateError",
                    message=f"Cannot continue from state: {session.status}",
                ),
            )

        # Process must be running
        if not session.process or not session.process.is_alive():
            return BreakpointResponse(
                hit=False,
                completed=False,
                error=ExecutionError(
                    type="SessionError",
                    message="Debug process is not running",
                ),
            )

        # Update status
        session.update_status(SessionStatus.RUNNING)

        # Send continue command with next breakpoint
        with Timer() as timer:
            try:
                command = {
                    "command": "continue",
                    "file": str(breakpoint_path),
                    "line": request.line,
                }
                session.conn.send(command)

                # Wait for response with timeout
                if session.conn.poll(timeout=DEFAULT_TIMEOUT_SECONDS):
                    response_data = session.conn.recv()

                    if response_data["status"] == "error":
                        session.update_status(SessionStatus.ERROR)
                        return BreakpointResponse(
                            hit=False,
                            completed=False,
                            error=ExecutionError(
                                type="ExecutionError",
                                message=response_data["message"],
                            ),
                        )

                    # Parse response
                    data = response_data["data"]
                    response = BreakpointResponse(**data)

                    # Update session state
                    if response.hit:
                        session.update_breakpoint(request.file, request.line)
                        session.update_status(SessionStatus.PAUSED)
                    elif response.completed:
                        session.update_status(SessionStatus.COMPLETED)
                    elif response.error:
                        session.update_status(SessionStatus.ERROR)

                    session.update_timings(timer.elapsed_ms)

                    return response

                else:
                    # Timeout
                    session.update_status(SessionStatus.ERROR)
                    return BreakpointResponse(
                        hit=False,
                        completed=False,
                        error=ExecutionError(
                            type="TimeoutError",
                            message=f"Execution timed out after {DEFAULT_TIMEOUT_SECONDS}s",
                        ),
                    )

            except Exception as e:
                session.update_status(SessionStatus.ERROR)
                return BreakpointResponse(
                    hit=False,
                    completed=False,
                    error=ExecutionError(
                        type=type(e).__name__,
                        message=str(e),
                    ),
                )

    def cleanup_all(self) -> None:
        """Clean up all active sessions."""
        session_ids = list(self.sessions.keys())
        for session_id in session_ids:
            with contextlib.suppress(Exception):
                self.end_session(session_id)

    # ========================================
    # Async Wrappers for MCP SDK Integration
    # ========================================

    async def create_session_async(self, request: StartSessionRequest) -> StartSessionResponse:
        """
        Async wrapper for create_session.
        
        Runs the synchronous create_session in a thread pool to avoid blocking.
        """
        return await asyncio.to_thread(self.create_session, request)

    async def get_state_async(self, session_id: str) -> SessionStateResponse:
        """
        Async wrapper for get_state.
        
        Runs the synchronous get_state in a thread pool to avoid blocking.
        """
        return await asyncio.to_thread(self.get_state, session_id)

    async def end_session_async(self, session_id: str) -> EndSessionResponse:
        """
        Async wrapper for end_session.
        
        Runs the synchronous end_session in a thread pool to avoid blocking.
        """
        return await asyncio.to_thread(self.end_session, session_id)

    async def run_to_breakpoint_async(
        self, session_id: str, request: BreakpointRequest
    ) -> BreakpointResponse:
        """
        Async wrapper for run_to_breakpoint.
        
        Runs the synchronous run_to_breakpoint in a thread pool to avoid blocking.
        """
        return await asyncio.to_thread(self.run_to_breakpoint, session_id, request)

    async def continue_execution_async(
        self, session_id: str, request: BreakpointRequest
    ) -> BreakpointResponse:
        """
        Async wrapper for continue_execution.
        
        Runs the synchronous continue_execution in a thread pool to avoid blocking.
        """
        return await asyncio.to_thread(self.continue_execution, session_id, request)
