from __future__ import annotations

import json
import logging
from pathlib import Path

from app.core.logging import configure_logging


def test_json_logging_single_line_and_rotation(tmp_path: Path) -> None:
    path = configure_logging(
        "INFO",
        tmp_path,
        json_logs=True,
        max_bytes=500,
        backup_count=2,
        log_name="json_test",
    )
    assert path is not None

    logger = logging.getLogger("json.test")
    logger.setLevel(logging.INFO)
    for index in range(20):
        logger.info("message-%02d", index, extra={"correlation_id": "corr-1"})

    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines
    payload = json.loads(lines[-1])
    assert payload["level"] == "INFO"
    assert payload["message"].startswith("message-")
    assert payload["correlation_id"] == "corr-1"
    assert all("\n" not in line for line in lines)

    rotated = list(tmp_path.glob("json_test.jsonl.*"))
    assert rotated, "expected a rotated JSON log file"