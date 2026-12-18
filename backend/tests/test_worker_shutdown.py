from __future__ import annotations

from workers.shutdown import (
    clear_shutdown_flag,
    request_shutdown,
    shutdown_requested,
)


def test_shutdown_flag_roundtrip(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("workers.shutdown.FLAG", tmp_path / "shutdown.flag")
    assert shutdown_requested() is False

    request_shutdown()
    assert shutdown_requested() is True
    assert (tmp_path / "shutdown.flag").read_text(encoding="utf-8") == "stop\n"

    clear_shutdown_flag()
    assert shutdown_requested() is False
