# Quickstart: Python Debugging MCP Tool

This guide shows how to use the tool locally.

## Prerequisites
- Python 3.11+
- A Python project/script in the workspace

## Basic Flow
1) Start a session (entry script path is project-relative):
```json
POST /sessions
{
  "entry": "tests/integration/samples/buggy_script.py",
  "args": ["--flag"],
  "env": {"FOO": "bar"}
}
```

2) Run to a breakpoint:
```json
POST /sessions/{sessionId}/breakpoint
{
  "file": "tests/integration/samples/buggy_script.py",
  "line": 12
}
```

3) Inspect returned locals in the response.

4) Continue to next breakpoint:
```json
POST /sessions/{sessionId}/continue
```

5) End the session:
```json
DELETE /sessions/{sessionId}
```

## Notes
- v1 supports line breakpoints only; no conditions or expression eval.
- Set timeouts and output limits in config if provided; defaults are conservative.
- Interpreter selection defaults to the server's Python; override via `pythonPath` when needed.
