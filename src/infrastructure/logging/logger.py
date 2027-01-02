import json
import os
import sys
import traceback
from collections import deque
from datetime import UTC, datetime
from typing import Any

LogLevel = str

LEVEL_WEIGHT: dict[str, int] = {
    "trace": 10,
    "debug": 20,
    "info": 30,
    "warn": 40,
    "error": 50,
    "fatal": 60,
}

LEVEL_COLOR: dict[str, str] = {
    "trace": "\u001b[90m",
    "debug": "\u001b[36m",
    "info": "\u001b[32m",
    "warn": "\u001b[33m",
    "error": "\u001b[31m",
    "fatal": "\u001b[1;31m",
}

RESET = "\u001b[0m"
_configured_level = os.environ.get("LOG_LEVEL", "info").lower()
minimum_level = _configured_level if _configured_level in LEVEL_WEIGHT else "info"
_recent_logs: deque[str] = deque(maxlen=200)


def recent_logs(limit: int = 15) -> list[str]:
    if limit <= 0:
        return []
    return list(_recent_logs)[-limit:]


def clear_recent_logs() -> None:
    _recent_logs.clear()


def serialize_error(value: Any) -> Any:
    if isinstance(value, BaseException):
        return {
            "name": type(value).__name__,
            "message": str(value),
            "stack": "".join(traceback.format_exception(type(value), value, value.__traceback__)),
        }
    return value


def write(level: str, message: str, details: Any = None) -> None:
    if LEVEL_WEIGHT[level] < LEVEL_WEIGHT[minimum_level]:
        return

    timestamp = datetime.now(UTC).strftime("%H:%M:%S.%f")[:12]
    is_tty = sys.stdout.isatty()
    color = LEVEL_COLOR[level] if is_tty else ""
    reset = RESET if is_tty else ""
    plain_prefix = f"{level.upper():<5} [{timestamp}] ({os.getpid()}):"
    prefix = f"{color}{level.upper():<5}{reset} [{timestamp}] ({os.getpid()}):"
    extra = "" if details is None else f" {json.dumps(serialize_error(details), default=str)}"
    line = f"{prefix} {message}{extra}\n"
    _recent_logs.append(f"{plain_prefix} {message}{extra}")
    stream = sys.stderr if level in ("error", "fatal") else sys.stdout
    stream.write(line)
    stream.flush()


class Logger:
    def trace(self, message: str, details: Any = None) -> None:
        write("trace", message, details)

    def debug(self, message: str, details: Any = None) -> None:
        write("debug", message, details)

    def info(self, message: str, details: Any = None) -> None:
        write("info", message, details)

    def warn(self, message: str, details: Any = None) -> None:
        write("warn", message, details)

    def error(self, message: str, details: Any = None) -> None:
        write("error", message, details)

    def fatal(self, message: str, details: Any = None) -> None:
        write("fatal", message, details)


logger = Logger()
