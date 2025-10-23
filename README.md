# Debug-MCP: Python Debugging via Model Context Protocol

A Model Context Protocol (MCP) tool that provides real debugging capabilities for Python code. Set breakpoints, run to specific lines, and capture local variables for inspection.

## Features

- **Breakpoint-based debugging**: Set breakpoints at any line in your Python code
- **Variable inspection**: Capture local variables with safe representation and size limits
- **Session management**: Multiple concurrent debug sessions with unique IDs
- **Isolation**: Each debug session runs in a separate subprocess for safety
- **MCP integration**: Full JSON-RPC 2.0 protocol support via stdio

## Requirements

- Python 3.11 or higher
- [uv](https://github.com/astral-sh/uv) for dependency management (recommended)

## Quick Start

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd Debug-MCP
```

2. Create virtual environment and install dependencies using `uv`:
```bash
uv venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
uv pip install -e ".[dev]"
```

Or using traditional pip:
```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### Running the MCP Server

```bash
mcp-debug --workspace /path/to/your/project
```

### Basic Usage

1. **Start a debug session**:
```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "sessions.create",
  "params": {
    "entry": "my_script.py",
    "args": ["--flag", "value"],
    "env": {"DEBUG": "1"}
  }
}
```

2. **Run to a breakpoint**:
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "sessions.breakpoint",
  "params": {
    "sessionId": "<session-id>",
    "file": "my_script.py",
    "line": 42
  }
}
```

3. **Get session state**:
```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "sessions.state",
  "params": {
    "sessionId": "<session-id>"
  }
}
```

4. **End session**:
```json
{
  "jsonrpc": "2.0",
  "id": 4,
  "method": "sessions.end",
  "params": {
    "sessionId": "<session-id>"
  }
}
```

## Development

### Running Tests

```bash
# All tests
pytest

# With coverage
pytest --cov=src/mcp_debug_tool --cov-report=html

# Specific test file
pytest tests/unit/test_sessions.py -v
```

### Code Quality

```bash
# Lint with ruff
ruff check .

# Auto-fix issues
ruff check --fix .

# Format code
ruff format .
```

### Project Structure

```
Debug-MCP/
├── src/
│   └── mcp_debug_tool/
│       ├── __init__.py       # Package initialization
│       ├── schemas.py        # Pydantic models
│       ├── utils.py          # Utilities and constants
│       ├── sessions.py       # Session management
│       ├── debugger.py       # bdb-based debugger
│       ├── runner.py         # Subprocess runner
│       └── server.py         # MCP server
├── tests/
│   ├── unit/                 # Unit tests
│   └── integration/          # Integration tests
├── specs/                    # Feature specifications
├── pyproject.toml           # Project configuration
├── pytest.ini               # Pytest settings
└── ruff.toml                # Ruff linter settings
```

## Safety and Limits

The tool enforces several safety limits to prevent resource exhaustion:

- **Execution timeout**: 20 seconds (default)
- **Output size limit**: 32KB
- **Variable depth**: 2 levels for nested objects
- **Container items**: 50 items maximum
- **String length**: 256 characters per representation
- **Workspace lock**: Execution restricted to workspace directory

## Architecture

### Components

1. **MCP Server** (`server.py`): JSON-RPC 2.0 endpoint handling stdio communication
2. **Session Manager** (`sessions.py`): Manages multiple debug sessions with lifecycle control
3. **Debugger Controller** (`debugger.py`): bdb-based breakpoint and variable capture
4. **Runner** (`runner.py`): Isolated subprocess execution with IPC communication
5. **Schemas** (`schemas.py`): Pydantic models for request/response validation

### Execution Flow

```
MCP Client → Server → Session Manager → Runner Process
                                          ↓
                                     Debugger Controller
                                          ↓
                                     User's Python Script
```

## Current Status

- ✅ Phase 1: Setup (Complete)
- ✅ Phase 2: Foundational (Complete)
- 🚧 Phase 3: User Story 1 (In Progress)
- ⏳ Phase 4: User Story 2 (Pending)
- ⏳ Phase 5: User Story 3 (Pending)

See `specs/001-python-debug-tool/tasks.md` for detailed task breakdown.

## Contributing

This project follows the SpecKit development methodology:

1. Check specifications in `specs/001-python-debug-tool/`
2. Follow the task breakdown in `tasks.md`
3. Ensure tests pass and code quality checks succeed
4. Update documentation as needed

## License

[Add your license here]

## Support

For issues and questions, please refer to the specification documents in `specs/001-python-debug-tool/`:
- `spec.md` - Feature specification
- `plan.md` - Technical implementation plan
- `data-model.md` - Data structures and relationships
- `research.md` - Technical decisions and rationale
