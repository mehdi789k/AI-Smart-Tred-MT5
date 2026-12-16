from __future__ import annotations

import pytest
from app.adapters import factory
from app.adapters.fake_mt5 import FakeMT5


@pytest.fixture(autouse=True)
def _reset_mt5_client():
    factory.reset_mt5_client_for_tests()
    yield
    factory.reset_mt5_client_for_tests()


class _Settings:
    def __init__(self, environment: str, allow_fake: bool) -> None:
        self.environment = environment
        self.allow_fake_mt5 = allow_fake


class _Real:
    initialized = True

    def initialize(self) -> bool:
        return self.initialized

    def last_error(self) -> str:
        return "boom"


def test_fake_only_in_dev_with_explicit_opt_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        factory,
        "get_settings",
        lambda: _Settings("dev", True),
    )
    assert isinstance(factory.get_mt5_client(), FakeMT5)


def test_fake_is_rejected_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        factory,
        "get_settings",
        lambda: _Settings("production", True),
    )
    monkeypatch.setattr(factory, "MT5Real", _Real)
    assert isinstance(factory.get_mt5_client(), _Real)


def test_real_adapter_is_used_when_fake_is_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        factory,
        "get_settings",
        lambda: _Settings("dev", False),
    )
    monkeypatch.setattr(factory, "MT5Real", _Real)
    assert isinstance(factory.get_mt5_client(), _Real)


def test_real_adapter_fails_closed_when_terminal_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _Unavailable(_Real):
        initialized = False

    monkeypatch.setattr(
        factory,
        "get_settings",
        lambda: _Settings("production", False),
    )
    monkeypatch.setattr(factory, "MT5Real", _Unavailable)
    with pytest.raises(factory.MT5UnavailableError, match="MT5 unavailable"):
        factory.get_mt5_client()