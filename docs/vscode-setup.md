# Using MCP Tool with VS Code Copilot

This guide explains how to use this Python debugging MCP tool with GitHub Copilot in VS Code.

## Prerequisites

- VS Code installed
- GitHub Copilot extension installed
- Python 3.11+ installed
- This project set up

## Setup Instructions

### 1. Install the Project

```bash
cd /path/to/Debug-MCP

# Create virtual environment
uv venv

# Install dependencies
uv pip install -e ".[dev,cli]"
```

### 2. Create VS Code MCP Configuration File

Add MCP server configuration to VS Code's settings directory.

**For macOS/Linux:**
```bash
mkdir -p ~/Library/Application\ Support/Code/User/globalStorage/github.copilot-chat
```

**For Windows:**
```cmd
mkdir %APPDATA%\Code\User\globalStorage\github.copilot-chat
```

### 3. Edit MCP Configuration File

Create or edit the following file:

**macOS/Linux:**
```
~/Library/Application Support/Code/User/globalStorage/github.copilot-chat/mcp.json
```

**Windows:**
```
%APPDATA%\Code\User\globalStorage\github.copilot-chat\mcp.json
```

Add the following content:

```json
{
  "mcpServers": {
    "python-debug": {
      "command": "uv",
      "args": [
        "run",
        "python",
        "-m",
        "mcp_debug_tool.server",
        "--workspace",
        "/Users/andersonkaina/Desktop/self/programings/Debug-MCP"
      ],
      "cwd": "/Users/andersonkaina/Desktop/self/programings/Debug-MCP",
      "env": {
        "PYTHONUNBUFFERED": "1"
      }
    }
  }
}
```

**Note:** Change the `--workspace` path and `cwd` to your actual project path.

### 4. Restart VS Code

Restart VS Code to apply the configuration.

### 5. Use in Copilot Chat

Open VS Code Copilot Chat and use the MCP tool as follows:

#### Example 1: Start Debug Session

```
@workspace I want to debug src/main.py in this project.
Use the sessions.create method to start a session with entry "src/main.py".
```

#### Example 2: Run to Breakpoint

```
@workspace In session [session-id], run to line 42 of src/main.py and
show me the local variables at that point.
```

#### Example 3: Continue to Next Breakpoint

```
@workspace Continue session [session-id] and run to line 100 of src/main.py.
```

## Available MCP Methods

This tool provides the following MCP methods:

### `sessions.create`
Create a new debug session.

**Parameters:**
```json
{
  "entry": "src/main.py",
  "args": ["--verbose"],
  "env": {"DEBUG": "true"}
}
```

**Response:**
```json
{
  "sessionId": "session-abc123",
  "entry": "src/main.py",
  "status": "created"
}
```

### `sessions.breakpoint`
Run to the specified breakpoint.

**Parameters:**
```json
{
  "sessionId": "session-abc123",
  "file": "src/main.py",
  "line": 42
}
```

**Response:**
```json
{
  "hit": true,
  "locals": {
    "x": "10",
    "name": "'Alice'",
    "items": "[1, 2, 3]"
  },
  "frameInfo": {
    "file": "src/main.py",
    "line": 42,
    "function": "process_data"
  }
}
```

### `sessions.continue`
Continue execution to the next breakpoint.

**Parameters:**
```json
{
  "sessionId": "session-abc123",
  "file": "src/main.py",
  "line": 100
}
```

### `sessions.state`
Get the current session state.

**Parameters:**
```json
{
  "sessionId": "session-abc123"
}
```

**Response:**
```json
{
  "sessionId": "session-abc123",
  "status": "paused",
  "entry": "src/main.py",
  "frameInfo": {
    "file": "src/main.py",
    "line": 42,
    "function": "process_data"
  }
}
```

### `sessions.end`
End the debug session.

**Parameters:**
```json
{
  "sessionId": "session-abc123"
}
```

## Troubleshooting

### MCP Server Won't Start

1. Verify paths are correct:
   ```bash
   which uv
   which python
   ```

2. Test by starting the server manually:
   ```bash
   cd /Users/andersonkaina/Desktop/self/programings/Debug-MCP
   uv run python -m mcp_debug_tool.server --workspace .
   ```

3. Check logs:
   - Select "GitHub Copilot Chat" in VS Code's Output panel
   - Look for MCP server error messages

### Session Timeout

The default timeout is 20 seconds. For long-running code,
you can adjust it with environment variables:

```json
{
  "mcpServers": {
    "python-debug": {
      "env": {
        "PYTHONUNBUFFERED": "1",
        "DEBUG_TIMEOUT": "60"
      }
    }
  }
}
```

### Path Not Found

Use absolute paths instead of relative paths:

```json
{
  "sessionId": "session-123",
  "file": "/Users/andersonkaina/Desktop/self/programings/Debug-MCP/src/main.py",
  "line": 42
}
```

## Usage Examples

### Complete Debug Workflow

```
User: @workspace There's a bug in src/buggy_script.py.
      Set a breakpoint at line 15 and check the variable values.

Copilot: First, I'll create a debug session...
         [calls sessions.create]
         
         Session session-xyz created.
         Running code to line 15...
         [calls sessions.breakpoint]
         
         Paused at line 15. Found the following variables:
         - counter: 0
         - result: []
         - data: [1, 2, 3, 4, 5]
         
         The counter is still 0. This might be the source of the bug.

User: I see. Can you also check line 30?

Copilot: Continuing execution to line 30...
         [calls sessions.continue]
         
         Paused at line 30:
         - counter: 5
         - result: [2, 4, 6, 8, 10]
         
         It appears to be working correctly here.
```

## References

- [MCP Specification](https://spec.modelcontextprotocol.io/)
- [VS Code Copilot Documentation](https://docs.github.com/en/copilot)
- [Project README](../README.md)
- [API Specification](../specs/001-python-debug-tool/spec.md)
