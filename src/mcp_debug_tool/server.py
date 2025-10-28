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
            # MCP standard methods
            "initialize": self.handle_initialize,
            "tools/list": self.handle_list_tools,
            "tools/call": self.handle_call_tool,
            # Legacy direct methods (for backward compatibility)
            "sessions.create": self.handle_create_session,
            "sessions.state": self.handle_get_state,
            "sessions.end": self.handle_end_session,
            "sessions.breakpoint": self.handle_breakpoint,
            "sessions.continue": self.handle_continue,
        }

    def handle_initialize(self, params: dict[str, Any]) -> dict[str, Any]:
        """
        Handle MCP initialize request.

        Args:
            params: Initialization parameters

        Returns:
            Server capabilities and information
        """
        return {
            "protocolVersion": "2024-11-05",
            "capabilities": {
                "tools": {}
            },
            "serverInfo": {
                "name": "python-debug",
                "version": "0.1.0"
            }
        }

    def handle_list_tools(self, params: dict[str, Any]) -> dict[str, Any]:
        """
        Handle tools/list request.

        Args:
            params: Request parameters

        Returns:
            List of available tools
        """
        return {
            "tools": [
                {
                    "name": "sessions_create",
                    "description": "Create a new debug session for a Python script",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "entry": {
                                "type": "string",
                                "description": "Project-relative path to the Python script to debug"
                            },
                            "args": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Command-line arguments for the script"
                            },
                            "env": {
                                "type": "object",
                                "description": "Environment variables as key-value pairs"
                            },
                            "pythonPath": {
                                "type": "string",
                                "description": "Path to Python interpreter (optional)"
                            }
                        },
                        "required": ["entry"]
                    }
                },
                {
                    "name": "sessions_breakpoint",
                    "description": "Run to a breakpoint and capture local variables",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "sessionId": {
                                "type": "string",
                                "description": "The debug session ID"
                            },
                            "file": {
                                "type": "string",
                                "description": "Project-relative path to the file"
                            },
                            "line": {
                                "type": "integer",
                                "description": "Line number (1-based)"
                            }
                        },
                        "required": ["sessionId", "file", "line"]
                    }
                },
                {
                    "name": "sessions_continue",
                    "description": "Continue execution to the next breakpoint",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "sessionId": {
                                "type": "string",
                                "description": "The debug session ID"
                            },
                            "file": {
                                "type": "string",
                                "description": "Project-relative path to the file"
                            },
                            "line": {
                                "type": "integer",
                                "description": "Line number (1-based)"
                            }
                        },
                        "required": ["sessionId", "file", "line"]
                    }
                },
                {
                    "name": "sessions_state",
                    "description": "Get the current state of a debug session",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "sessionId": {
                                "type": "string",
                                "description": "The debug session ID"
                            }
                        },
                        "required": ["sessionId"]
                    }
                },
                {
                    "name": "sessions_end",
                    "description": "End a debug session and clean up resources",
                    "inputSchema": {
                        "type": "object",
                        "properties": {
                            "sessionId": {
                                "type": "string",
                                "description": "The debug session ID"
                            }
                        },
                        "required": ["sessionId"]
                    }
                }
            ]
        }

    def handle_call_tool(self, params: dict[str, Any]) -> dict[str, Any]:
        """
        Handle tools/call request.

        Args:
            params: Tool call parameters with name and arguments

        Returns:
            Tool execution result
        """
        tool_name = params.get("name")
        arguments = params.get("arguments", {})

        # Map tool names to handlers
        tool_handlers = {
            "sessions_create": self.handle_create_session,
            "sessions_breakpoint": self.handle_breakpoint,
            "sessions_continue": self.handle_continue,
            "sessions_state": self.handle_get_state,
            "sessions_end": self.handle_end_session,
        }

        if tool_name not in tool_handlers:
            raise ValueError(f"Unknown tool: {tool_name}")

        handler = tool_handlers[tool_name]
        result = handler(arguments)

        # Convert to dict if it's a Pydantic model
        if hasattr(result, "model_dump"):
            result = result.model_dump()

        return {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(result, indent=2)
                }
            ]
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
        session_id = params["sessionId"]
        request = BreakpointRequest(file=params["file"], line=params["line"])

        return self.session_manager.continue_execution(session_id, request)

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
