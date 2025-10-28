"""
Utility functions for the MCP debug tool.

Includes:
- Safe path resolution and validation
- Execution limits and constants
- Logging helpers
"""

import logging
import time
from pathlib import Path

# Execution guard constants
DEFAULT_TIMEOUT_SECONDS = 20
MAX_OUTPUT_BYTES = 32 * 1024  # 32KB
MAX_DEPTH = 2
MAX_CONTAINER_ITEMS = 50
MAX_REPR_LENGTH = 256
MAX_ARGS_COUNT = 20
MAX_ARG_LENGTH = 512
MAX_ENV_ENTRIES = 50
MAX_ENV_KEY_LENGTH = 64
MAX_ENV_VALUE_LENGTH = 1024


def resolve_workspace_path(workspace_root: Path, relative_path: str) -> Path:
    """
    Resolve a project-relative path safely within the workspace.

    Args:
        workspace_root: Absolute path to workspace root
        relative_path: Project-relative path string

    Returns:
        Absolute resolved path

    Raises:
        ValueError: If path escapes workspace or doesn't exist
    """
    if not workspace_root.is_absolute():
        raise ValueError(f"Workspace root must be absolute: {workspace_root}")

    # Resolve the path
    resolved = (workspace_root / relative_path).resolve()

    # Ensure it's within workspace
    try:
        resolved.relative_to(workspace_root)
    except ValueError as e:
        raise ValueError(
            f"Path {relative_path} escapes workspace {workspace_root}"
        ) from e

    return resolved


def get_executable_lines(file_path: Path) -> set[int]:
    """
    Get set of line numbers that contain executable code.

    Uses the dis module to find lines with bytecode instructions.
    This excludes blank lines, comments, and non-executable statements.

    Args:
        file_path: Absolute path to Python file

    Returns:
        Set of 1-based line numbers with executable code
    """
    import dis
    
    try:
        with open(file_path, encoding='utf-8', errors='ignore') as f:
            source = f.read()
        
        # Compile the source code
        code = compile(source, str(file_path), 'exec')
        
        # Get line numbers from bytecode
        executable_lines = set()
        
        def extract_lines(code_obj):
            """Recursively extract line numbers from code object."""
            # Get line numbers from this code object
            try:
                for _, lineno in dis.findlinestarts(code_obj):
                    if lineno:
                        executable_lines.add(lineno)
            except Exception:
                pass
            
            # Recursively process nested code objects (functions, classes)
            for const in code_obj.co_consts:
                if hasattr(const, 'co_code'):
                    extract_lines(const)
        
        extract_lines(code)
        return executable_lines
        
    except SyntaxError:
        # If file has syntax errors, return empty set
        return set()
    except Exception:
        # For any other error, return empty set
        return set()


def validate_file_and_line(file_path: Path, line: int, check_executable: bool = True) -> None:
    """
    Validate that a file exists and line number is within range.
    
    Optionally checks if the line contains executable code.

    Args:
        file_path: Absolute path to Python file
        line: 1-based line number
        check_executable: If True, verify line contains executable code

    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If line is out of range or not executable
    """
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    if not file_path.is_file():
        raise ValueError(f"Not a file: {file_path}")

    if line < 1:
        raise ValueError(f"Line number must be >= 1, got {line}")

    # Count lines in file
    with open(file_path, encoding='utf-8', errors='ignore') as f:
        line_count = sum(1 for _ in f)

    if line > line_count:
        raise ValueError(f"Line {line} exceeds file length ({line_count} lines)")
    
    # Check if line is executable
    if check_executable:
        executable_lines = get_executable_lines(file_path)
        if executable_lines and line not in executable_lines:
            # Find nearest executable line for helpful error message
            nearest = find_nearest_executable_line(line, executable_lines)
            if nearest:
                raise ValueError(
                    f"Line {line} does not contain executable code. "
                    f"Nearest executable line: {nearest}"
                )
            else:
                raise ValueError(f"Line {line} does not contain executable code.")


def find_nearest_executable_line(target: int, executable_lines: set[int]) -> int | None:
    """
    Find the nearest executable line to a target line.

    Args:
        target: Target line number
        executable_lines: Set of executable line numbers

    Returns:
        Nearest executable line number, or None if no executable lines
    """
    if not executable_lines:
        return None
    
    # Find the closest line
    closest = min(executable_lines, key=lambda x: abs(x - target))
    return closest


def truncate_string(s: str, max_length: int = MAX_REPR_LENGTH) -> tuple[str, bool]:
    """
    Truncate a string if it exceeds max length.

    Args:
        s: String to truncate
        max_length: Maximum allowed length

    Returns:
        Tuple of (truncated_string, was_truncated)
    """
    if len(s) <= max_length:
        return s, False

    return s[:max_length] + "...", True


def safe_repr(obj, depth: int = 0, max_depth: int = MAX_DEPTH) -> tuple[str, bool]:
    """
    Safe representation of an object with depth and size limits.

    Args:
        obj: Object to represent
        depth: Current recursion depth
        max_depth: Maximum recursion depth

    Returns:
        Tuple of (repr_string, was_truncated)
    """
    if depth >= max_depth:
        return f"<max depth reached: {type(obj).__name__}>", True

    try:
        # Get basic repr
        repr_str = repr(obj)
        return truncate_string(repr_str)
    except Exception:
        return f"<repr failed: {type(obj).__name__}>", True


# Logging configuration
def setup_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    """
    Set up logger for the module.

    Args:
        name: Logger name
        level: Logging level

    Returns:
        Configured logger
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)

    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


def log_request(logger: logging.Logger, method: str, params: dict) -> None:
    """
    Log incoming request.

    Args:
        logger: Logger instance
        method: Method name
        params: Request parameters
    """
    logger.info(f"Request: {method} with params: {params}")


def log_response(logger: logging.Logger, method: str, duration_ms: float, success: bool) -> None:
    """
    Log response with timing.

    Args:
        logger: Logger instance
        method: Method name
        duration_ms: Duration in milliseconds
        success: Whether request succeeded
    """
    status = "success" if success else "error"
    logger.info(f"Response: {method} completed in {duration_ms:.2f}ms - {status}")


class Timer:
    """Context manager for timing operations."""

    def __init__(self):
        self.start_time = 0.0
        self.elapsed_ms = 0.0

    def __enter__(self):
        self.start_time = time.time()
        return self

    def __exit__(self, *args):
        self.elapsed_ms = (time.time() - self.start_time) * 1000


def format_traceback(exc_type, exc_value, exc_tb, max_frames: int = 10, max_length: int = 2048) -> str:
    """
    Format exception traceback with frame and length limits.

    Args:
        exc_type: Exception type
        exc_value: Exception value
        exc_tb: Traceback object
        max_frames: Maximum number of frames to include
        max_length: Maximum total length of traceback string

    Returns:
        Formatted and truncated traceback string
    """
    import traceback

    # Format the traceback
    lines = traceback.format_exception(exc_type, exc_value, exc_tb, limit=max_frames)
    full_traceback = "".join(lines)

    # Truncate if too long
    if len(full_traceback) > max_length:
        return full_traceback[:max_length] + "\n... (truncated)"

    return full_traceback

