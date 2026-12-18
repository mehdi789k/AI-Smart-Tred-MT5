from __future__ import annotations

from app.core.config import Settings
from app.services.risk.live_config import live_execution_gate


def _settings(
    *,
    paper_only: bool = False,
    live_demo: bool = True,
    live_approval_enabled: bool = True,
) -> Settings:
    return Settings(
        _env_file=None,
        paper_only=paper_only,
        live_demo=live_demo,
        live_approval_enabled=live_approval_enabled,
    )


def test_paper_only_blocks_live() -> None:
    check = live_execution_gate(_settings(paper_only=True))
    assert check.allowed is False
    assert check.code == "paper_only"


def test_demo_flag_blocks_live() -> None:
    check = live_execution_gate(_settings(live_demo=False))
    assert check.allowed is False
    assert check.code == "live_demo_disabled"


def test_approval_flag_blocks_live() -> None:
    check = live_execution_gate(_settings(live_approval_enabled=False))
    assert check.allowed is False
    assert check.code == "approval_disabled"


def test_all_flags_allow_live() -> None:
    check = live_execution_gate(_settings())
    assert check.allowed is True
    assert check.code == "ok"
