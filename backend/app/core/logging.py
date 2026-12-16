"""JSON logs with rotation (P8-T4.2/T4.1).

The worker and API write one JSON object per line to ``logs/<name>.jsonl``;
the console keeps the usual text format. Callers can disable JSON output for
hermetic tests with ``json_logs=False``.
"""

from __future__ import annotations

import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

_RESERVED = {
    "args",
    "asctime",
    "created",
    "exc_info",
    "exc_text",
    "filename",
    "funcName",
    "levelname",
    "levelno",
    "lineno",
    "message",
    "module",
    "msecs",
    "msg",
    "name",
    "pathname",
    "process",
    "processName",
    "relativeCreated",
    "stack_info",
    "thread",
    "threadName",
    "taskName",
}


class JsonFormatter(logging.Formatter):
    """Render a log record as a single JSON line (never a secret dump)."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        for key, value in record.__dict__.items():
            if key in _RESERVED or key.startswith("_"):
                continue
            payload[key] = value
        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(
    level: str = "INFO",
    log_dir: Path | str = "logs",
    *,
    json_logs: bool = True,
    max_bytes: int = 10_000_000,
    backup_count: int = 5,
    log_name: str = "app",
) -> Path | None:
    """Attach a rotating JSON file handler to the root logger.

    Returns the log path when JSON logging was enabled, otherwise ``None``.
    Repeated calls for the same file do not add duplicate handlers.
    """

    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    if not json_logs:
        return None
    directory = Path(log_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{log_name}.jsonl"
    for handler in root.handlers:
        if (
            isinstance(handler, RotatingFileHandler)
            and getattr(handler, "_app_json_handler", False)
            and Path(handler.baseFilename) == path
        ):
            return path
    handler = RotatingFileHandler(
        path,
        maxBytes=max(1, max_bytes),
        backupCount=max(0, backup_count),
        encoding="utf-8",
    )
    handler.setFormatter(JsonFormatter())
    handler._app_json_handler = True
    root.addHandler(handler)
    return path