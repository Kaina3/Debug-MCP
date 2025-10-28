# Debug-MCP: Python Debugging via Model Context Protocol

A Python debugging tool that exposes breakpoint-based debugging capabilities through a clean API and CLI, designed for integration with AI assistants and development tools.

English | [日本語](README.ja.md)

## Features

- **Breakpoint Debugging**: Set breakpoints and inspect local variables at runtime
- **Session Management**: Isolated debug sessions with timeout protection  
- **Dual Interface**: 
  - **CLI**: Interactive debugging with beautiful table output
  - **MCP Server**: Official MCP SDK-based integration for AI assistants
- **Safe Execution**: Sandboxed subprocess execution with configurable limits
- **Type Safety**: Pydantic v2 schemas for request/response validation
- **Async Support**: Built on MCP SDK with full async/await support
- **Comprehensive Testing**: 134 tests covering unit and integration scenarios

## Quick Start

### Installation

```bash
# Clone repository
git clone https://github.com/your-org/Debug-MCP.git
cd Debug-MCP

# Create virtual environment
uv venv

# Install with CLI support
uv pip install -e ".[cli]"
```

### VS Code Copilot Integration

To use this tool with GitHub Copilot in VS Code, set up the MCP server configuration.

**See [VS Code Setup Guide](docs/vscode-setup.md) for detailed instructions.**

**Quick Setup (Using from Debug-MCP repository):**

1. Create MCP config directory (macOS/Linux):
   ```bash
   mkdir -p ~/Library/Application\ Support/Code/User/globalStorage/github.copilot-chat
   ```

2. Edit `mcp.json` file:
   ```json
   {
     "mcpServers": {
       "python-debug": {
         "command": "uv",
         "args": ["run", "mcp-debug-server", "--workspace", "${workspaceFolder}"],
         "env": {"PYTHONUNBUFFERED": "1"}
       }
     }
   }
   ```

3. Restart VS Code

**Using from Another Repository:**

When using this tool from a different repository, specify the Debug-MCP installation path:

```json
{
  "mcpServers": {
    "python-debug": {
      "command": "uv",
      "args": [
        "--directory",
        "/absolute/path/to/Debug-MCP",
        "run",
        "mcp-debug-server",
        "--workspace",
        "${workspaceFolder}"
      ],
      "env": {
        "PYTHONUNBUFFERED": "1"
      }
    }
  }
}
```

Replace `/absolute/path/to/Debug-MCP` with the actual path to your Debug-MCP installation.

**Using Copilot Chat:**

```
@workspace Set a breakpoint at line 42 in src/main.py and 
show me the local variables at that point.
```

See `mcp-config-example.json` for a complete configuration example.

### CLI Usage (Recommended for Interactive Debugging)

```bash
# Start a debug session
SESSION_ID=$(uv run mcp-debug start-session src/app.py | jq -r .sessionId)

# Run to breakpoint and inspect locals  
uv run mcp-debug run-to-breakpoint $SESSION_ID src/app.py 42 --format table

# Continue to next breakpoint
uv run mcp-debug continue $SESSION_ID src/app.py 100 --format table

# Check session state
uv run mcp-debug state $SESSION_ID --format table

# End session
uv run mcp-debug end $SESSION_ID
```

See [Quickstart Guide](specs/001-python-debug-tool/quickstart.md) for more CLI examples.

### API Usage (Python Integration)

```python
from pathlib import Path
from mcp_debug_tool.sessions import SessionManager
from mcp_debug_tool.schemas import StartSessionRequest, BreakpointRequest

# Initialize
workspace = Path.cwd()
manager = SessionManager(workspace)

# Create session
req = StartSessionRequest(entry="src/main.py", args=["--verbose"])
session = manager.create_session(req)

# Run to breakpoint
bp_req = BreakpointRequest(file="src/main.py", line=15)
result = manager.run_to_breakpoint(session.sessionId, bp_req)

if result.hit:
    print(f"Paused at {result.frameInfo.file}:{result.frameInfo.line}")
    print(f"Locals: {result.locals}")

# Continue execution
continue_result = manager.continue_execution(
    session.sessionId, 
    BreakpointRequest(file="src/main.py", line=42)
)

# Cleanup
manager.end_session(session.sessionId)
```

## Safety & Constraints

### Execution Limits

- **Timeout**: 20 seconds per breakpoint operation (configurable)
- **Output Capture**: 10MB maximum per session
- **Variable Depth**: Max 2 levels of nesting in local variable inspection  
- **Collection Size**: Max 50 items shown in lists/dicts
- **String Length**: Max 256 characters before truncation

### Security

- **Path Validation**: Only project-relative paths allowed (no `..` traversal)
- **Subprocess Isolation**: Debuggee runs in isolated subprocess
- **Working Directory**: Locked to workspace root
- **No Network**: Debuggee has no special network access (app code may still use network)

⚠️ **Important**: The debugger executes user code with minimal restrictions. Only debug trusted code.

## Development

### Setup

See [docs/development.md](docs/development.md) for detailed setup instructions.

Quick commands:
```bash
# Run all tests (134 tests)
uv run pytest

# Run tests with coverage
uv run pytest --cov=src/mcp_debug_tool --cov-report=html

# Lint
uv run ruff check .

# Format  
uv run ruff format .

# Auto-fix lint issues
uv run ruff check --fix .
```

### Project Structure

```
Debug-MCP/
├── src/
│   ├── mcp_debug_tool/      # Core debugging engine
│   │   ├── server.py        # MCP SDK-based server (v0.2.0+)
│   │   ├── sessions.py      # Session management
│   │   ├── debugger.py      # bdb-based debugger
│   │   ├── runner.py        # Subprocess runner
│   │   ├── schemas.py       # Pydantic models
│   │   └── utils.py         # Variable repr helpers
│   └── cli/
│       └── main.py          # Typer CLI
├── tests/
│   ├── unit/                # Unit tests (debugger, schemas, sessions)
│   └── integration/         # Integration tests (end-to-end workflows)
├── specs/
│   └── 001-python-debug-tool/  # Specification documents
└── docs/                    # Additional documentation
```

## Documentation

- [VS Code Setup Guide](docs/vscode-setup.md) - How to use MCP tool with VS Code Copilot ⭐
- [Quickstart Guide](specs/001-python-debug-tool/quickstart.md) - CLI and API usage examples
- [Specification](specs/001-python-debug-tool/spec.md) - Complete feature specification  
- [Data Model](specs/001-python-debug-tool/data-model.md) - Entity schemas and validation rules
- [Research](specs/001-python-debug-tool/research.md) - Design decisions and rationale
- [Development Guide](docs/development.md) - Setup and contribution guide
- [Performance Tuning](docs/performance-tuning.md) - Timeout and resource configuration
- [Roadmap](docs/roadmap.md) - Planned v2 features

## Current Status

**v0.2.0 Released! MCP SDK Migration Complete** 🎉

- ✅ Phase 1: Foundation (Complete - 6/6 tests passing)
- ✅ Phase 2: Core Logic (Complete - 28/28 tests passing)
- ✅ Phase 3: Session Lifecycle (Complete - 29/29 tests passing)
- ✅ Phase 4: Breakpoint Operations (Complete - 41/41 tests passing)
- ✅ Phase 5: Error Visibility (Complete - 71/71 tests passing)
- ✅ Phase 6: MCP SDK Migration (Complete - SDK-based server with async support)

**Total: 134/134 tests passing (100%)**

**What's New in v0.2.0:**
- Official MCP SDK integration
- Full async/await support
- Simplified server implementation (~30% code reduction)
- Improved error handling and type safety
- All tools working via MCP protocol decorators

## Limitations (v1)

- **Line breakpoints only**: No conditional breakpoints or expressions
- **Script entry only**: No module (`python -m`) or pytest target support  
- **No stepping**: Only run-to-breakpoint and continue operations
- **Single-threaded**: No support for multi-threaded debugging

See [docs/roadmap.md](docs/roadmap.md) for planned v2 enhancements.

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes with tests
4. Run tests and linting (`uv run pytest && uv run ruff check .`)
5. Commit changes (`git commit -m 'Add amazing feature'`)
6. Push to branch (`git push origin feature/amazing-feature`)
7. Open a Pull Request

## License

[Add your license here]

## Acknowledgments

Built with:
- [bdb/pdb](https://docs.python.org/3/library/bdb.html) - Python's standard debugger framework
- [Pydantic](https://docs.pydantic.dev/) - Data validation using Python type annotations
- [Typer](https://typer.tiangolo.com/) - CLI framework built on Click
- [Rich](https://rich.readthedocs.io/) - Beautiful terminal formatting
- [pytest](https://pytest.org/) - Testing framework
