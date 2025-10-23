"""
MCP server implementation for Python debugging tool.

Provides stdio-based MCP endpoints for debug session management.
"""

import json
import sys
from pathlib import Path
from typing import Any

from .schemas import (
    BreakpointRequest,
    BreakpointResponse,
    ContinueResponse,
    EndSessionResponse,
    SessionStateResponse,
    StartSessionRequest,
    StartSessionResponse,
)
from .sessions import SessionManager
from .utils import Timer, log_request, log_response, setup_logger

# Initialize logger
logger = setup_logger("mcp_debug_tool")


class MCPServer:
    """
    MCP server for debug tool.

    Handles stdio-based communication and routes to session manager.
    """

    def __init__(self, workspace_root: Path):
        self.workspace_root = workspace_root
        self.session_manager = SessionManager(workspace_root)
        self.methods = {
            "sessions.create": self.handle_create_session,
            "sessions.state": self.handle_get_state,
            "sessions.end": self.handle_end_session,
            "sessions.breakpoint": self.handle_breakpoint,
            "sessions.continue": self.handle_continue,
        }

    def handle_create_session(self, params: dict[str, Any]) -> StartSessionResponse:
        """
        Handle session creation request.

        Args:
            params: Request parameters

        Returns:
            Session creation response
        """
        request = StartSessionRequest(**params)
        return self.session_manager.create_session(request)

    def handle_get_state(self, params: dict[str, Any]) -> SessionStateResponse:
        """
        Handle get state request.

        Args:
            params: Request parameters with sessionId

        Returns:
            Current session state
        """
        session_id = params["sessionId"]
        return self.session_manager.get_state(session_id)

    def handle_end_session(self, params: dict[str, Any]) -> EndSessionResponse:
        """
        Handle end session request.

        Args:
            params: Request parameters with sessionId

        Returns:
            End confirmation
        """
        session_id = params["sessionId"]
        return self.session_manager.end_session(session_id)

    def handle_breakpoint(self, params: dict[str, Any]) -> BreakpointResponse:
        """
        Handle run to breakpoint request.

        Args:
            params: Request parameters with sessionId, file, line

        Returns:
            Breakpoint response with locals
        """
        session_id = params["sessionId"]
        request = BreakpointRequest(file=params["file"], line=params["line"])

        return self.session_manager.run_to_breakpoint(session_id, request)

    def handle_continue(self, params: dict[str, Any]) -> ContinueResponse:
        """
        Handle continue request.

        Args:
            params: Request parameters with sessionId

        Returns:
            Continue response
        """
        # This is a placeholder - full implementation in Phase 4
        session_id = params["sessionId"]
        # Verify session exists
        self.session_manager.get_session(session_id)

        # TODO: Implement actual continue logic in Phase 4
        return ContinueResponse(
            hit=False,
            completed=True,
            error={"type": "NotImplemented", "message": "Continue execution not yet implemented"},
        )

    def handle_request(self, request: dict[str, Any]) -> dict[str, Any]:
        """
        Handle incoming MCP request.

        Args:
            request: MCP request message

        Returns:
            MCP response message
        """
        method = request.get("method")
        params = request.get("params", {})
        request_id = request.get("id")

        with Timer() as timer:
            try:
                log_request(logger, method, params)

                if method not in self.methods:
                    raise ValueError(f"Unknown method: {method}")

                handler = self.methods[method]
                result = handler(params)

                # Convert to dict if it's a Pydantic model
                if hasattr(result, "model_dump"):
                    result = result.model_dump()

                log_response(logger, method, timer.elapsed_ms, success=True)

                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": result,
                }

            except Exception as e:
                log_response(logger, method, timer.elapsed_ms, success=False)
                logger.error(f"Error handling {method}: {type(e).__name__}: {e}")

                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {
                        "code": -32603,
                        "message": str(e),
                        "data": {"type": type(e).__name__},
                    },
                }

    def run(self) -> None:
        """
        Run the MCP server (stdio mode).

        Reads JSON-RPC messages from stdin and writes responses to stdout.
        """
        logger.info(f"MCP Debug Server started - workspace: {self.workspace_root}")

        try:
            for line in sys.stdin:
                line = line.strip()
                if not line:
                    continue

                try:
                    request = json.loads(line)
                    response = self.handle_request(request)
                    print(json.dumps(response), flush=True)

                except json.JSONDecodeError as e:
                    logger.error(f"Invalid JSON: {e}")
                    error_response = {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {
                            "code": -32700,
                            "message": "Parse error",
                            "data": str(e),
                        },
                    }
                    print(json.dumps(error_response), flush=True)

        except KeyboardInterrupt:
            logger.info("Server interrupted")
        finally:
            self.session_manager.cleanup_all()
            logger.info("Server shutdown complete")


def main() -> None:
    """Main entry point for MCP server."""
    import argparse

    parser = argparse.ArgumentParser(description="MCP Debug Tool Server")
    parser.add_argument(
        "--workspace",
        type=Path,
        default=Path.cwd(),
        help="Workspace root directory",
    )
    args = parser.parse_args()

    server = MCPServer(workspace_root=args.workspace.resolve())
    server.run()


if __name__ == "__main__":
    main()
