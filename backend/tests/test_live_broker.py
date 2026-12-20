from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

import app.adapters.mt5_live as live_module
import pytest
from app.adapters.mt5_client import AccountInfo, PositionInfo, SymbolInfo, TerminalInfo
from app.adapters.mt5_live import MT5Live
from app.execution.live_broker import LiveOrderRequest


def _adapter(
    monkeypatch: pytest.MonkeyPatch,
    *,
    filling: int = 1,
    ask: float = 2000.0,
    bid: float = 1999.9,
) -> MT5Live:
    adapter = MT5Live()
    adapter._initialized = True  # noqa: SLF001 - test fixture
    monkeypatch.setattr(
        MT5Live,
        "symbol",
        lambda self, symbol: SymbolInfo(
            name=symbol,
            contract_size=100.0,
            volume_min=0.01,
            volume_max=100.0,
            volume_step=0.01,
            digits=2,
            point=0.01,
        ),
    )
    monkeypatch.setattr(
        live_module.mt5,
        "symbol_info_tick",
        lambda symbol: SimpleNamespace(ask=ask, bid=bid),
    )
    monkeypatch.setattr(
        live_module.mt5,
        "symbol_info",
        lambda symbol: SimpleNamespace(filling_mode=filling),
    )
    return adapter


def _request(**overrides: object) -> LiveOrderRequest:
    values: dict[str, object] = {
        "strategy_id": 1,
        "symbol": "XAUUSD_l",
        "side": "buy",
        "order_type": "market",
        "volume": 0.01,
        "request_price": 2000.0,
        "stop_loss": 1990.0,
        "take_profit": 2020.0,
        "magic": 20261218,
        "comment": "LIVE-TEST",
        "deviation_points": 30,
    }
    values.update(overrides)
    return LiveOrderRequest(**values)  # type: ignore[arg-type]


def test_send_market_buy_maps_tickets_and_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _adapter(monkeypatch)
    captured: dict[str, object] = {}

    def fake_order_send(request: object) -> object:
        captured["request"] = request
        return SimpleNamespace(
            retcode=10009,
            order=123,
            deal=456,
            volume=0.01,
            price=2000.0,
            comment="ok",
        )

    monkeypatch.setattr(live_module.mt5, "order_send", fake_order_send)
    result = adapter.send(_request())

    assert result.accepted is True
    assert result.code == "ok"
    assert result.retcode == 10009
    assert result.order_ticket == 123
    assert result.deal_ticket == 456
    assert result.volume == 0.01

    request = captured["request"]
    assert request.symbol == "XAUUSD_l"
    assert request.volume == 0.01
    assert request.type == live_module.mt5.ORDER_TYPE_BUY
    assert request.price == 2000.0
    assert request.sl == 1990.0
    assert request.tp == 2020.0
    assert request.magic == 20261218
    assert request.comment == "LIVE-TEST"
    assert request.deviation == 30
    assert request.type_filling == live_module.mt5.ORDER_FILLING_FOK


def test_send_partial_is_accepted_with_filled_volume(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _adapter(monkeypatch)

    def fake_order_send(request: object) -> object:
        return SimpleNamespace(
            retcode=10010,
            order=124,
            deal=457,
            volume=0.006,
            price=2000.0,
            comment="partial",
        )

    monkeypatch.setattr(live_module.mt5, "order_send", fake_order_send)
    result = adapter.send(_request())

    assert result.accepted is True
    assert result.code == "partial"
    assert result.volume == 0.006
    assert result.order_ticket == 124


def test_check_requote_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _adapter(monkeypatch)

    def fake_order_check(request: object) -> tuple:
        return (10004, 0, 0.0, 0.0, "requote", request)

    monkeypatch.setattr(live_module.mt5, "order_check", fake_order_check)
    result = adapter.check(_request())

    assert result.accepted is False
    assert result.code == "requote"
    assert result.retcode == 10004


def test_limit_order_is_not_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _adapter(monkeypatch)
    called = {"send": False}

    def fake_order_send(request: object) -> object:
        called["send"] = True
        raise AssertionError("limit order must not reach order_send")

    monkeypatch.setattr(live_module.mt5, "order_send", fake_order_send)
    result = adapter.send(_request(order_type="limit"))

    assert result.accepted is False
    assert result.code == "pending_not_supported"
    assert called["send"] is False


def test_invalid_volume_is_rejected_before_broker(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _adapter(monkeypatch)
    called = {"send": False}

    def fake_order_send(request: object) -> object:
        called["send"] = True
        raise AssertionError("invalid volume must not reach order_send")

    monkeypatch.setattr(live_module.mt5, "order_send", fake_order_send)
    result = adapter.send(_request(volume=0))

    assert result.accepted is False
    assert result.code == "invalid_volume"
    assert called["send"] is False


def test_no_filling_mode_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _adapter(monkeypatch, filling=0)
    result = adapter.send(_request())
    assert result.accepted is False
    assert result.code == "no_filling_mode"


def test_check_selects_symbol_when_not_in_market_watch(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = MT5Live()
    adapter._initialized = True  # noqa: SLF001 - test fixture
    calls: list[str] = []
    selected: list[tuple[str, bool]] = []

    def fake_symbol(self: MT5Live, symbol: str) -> SymbolInfo | None:
        calls.append(symbol)
        if len(calls) == 1:
            return None
        return SymbolInfo(
            name=symbol,
            contract_size=100.0,
            volume_min=0.01,
            volume_max=100.0,
            volume_step=0.01,
            digits=2,
            point=0.01,
        )

    def fake_symbol_select(symbol: str, visible: bool) -> bool:
        selected.append((symbol, visible))
        return True

    monkeypatch.setattr(MT5Live, "symbol", fake_symbol)
    monkeypatch.setattr(live_module.mt5, "symbol_select", fake_symbol_select)
    monkeypatch.setattr(
        live_module.mt5,
        "symbol_info_tick",
        lambda symbol: SimpleNamespace(ask=2000.0, bid=1999.9),
    )
    monkeypatch.setattr(
        live_module.mt5,
        "symbol_info",
        lambda symbol: SimpleNamespace(filling_mode=1),
    )

    def fake_order_check(request: object) -> tuple:
        assert request.symbol == "XAUUSD_l"
        return (10009, 0, 0.01, 2000.0, "ok", request)

    monkeypatch.setattr(live_module.mt5, "order_check", fake_order_check)

    result = adapter.check(_request())

    assert result.accepted is True
    assert calls == ["XAUUSD_l", "XAUUSD_l"]
    assert selected == [("XAUUSD_l", True)]


def test_close_uses_position_deal(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _adapter(monkeypatch)
    position = PositionInfo(
        ticket=555,
        symbol="XAUUSD_l",
        type=live_module.mt5.POSITION_TYPE_BUY,
        volume=0.01,
        open_price=2000.0,
        current_price=1999.9,
        profit=0.0,
        magic=0,
        comment="",
    )
    monkeypatch.setattr(MT5Live, "positions", lambda self, symbol=None: [position])
    captured: dict[str, object] = {}

    def fake_order_send(request: object) -> object:
        captured["request"] = request
        return SimpleNamespace(
            retcode=10009,
            order=777,
            deal=888,
            volume=0.01,
            price=1999.9,
            comment="closed",
        )

    monkeypatch.setattr(live_module.mt5, "order_send", fake_order_send)
    result = adapter.close(555, 0.01)

    assert result.accepted is True
    assert result.code == "ok"
    assert result.order_ticket == 777
    assert result.deal_ticket == 888
    request = captured["request"]
    assert request.position == 555
    assert request.type == live_module.mt5.ORDER_TYPE_SELL
    assert request.volume == 0.01
    assert request.comment == "CLOSE"


def test_history_deals_maps_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _adapter(monkeypatch)
    row = SimpleNamespace(
        ticket=9001,
        order=9002,
        position=9003,
        symbol="XAUUSD_l",
        type=0,
        volume=0.01,
        price=2000.0,
        profit=1.25,
        commission=0.1,
        swap=0.0,
        time=1767225600,
    )
    monkeypatch.setattr(live_module.mt5, "history_deals_get", lambda start, end: [row])

    deals = adapter.history_deals(datetime(2026, 1, 1, tzinfo=UTC))

    assert len(deals) == 1
    deal = deals[0]
    assert deal.ticket == 9001
    assert deal.order_ticket == 9002
    assert deal.position_ticket == 9003
    assert deal.symbol == "XAUUSD_l"
    assert deal.volume == 0.01
    assert deal.profit == 1.25


def test_connection_fingerprint_is_stable_and_binding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _adapter(monkeypatch)
    account = AccountInfo(
        login=91570948,
        server="LiteFinance-MT5-Demo",
        company="LiteFinance Global LLC",
        currency="USD",
        balance=1046.17,
        equity=1046.17,
        margin=0.0,
        free_margin=1046.17,
        leverage=100,
    )
    terminal = TerminalInfo(
        terminal_path="C:\\Terminal\\terminal64.exe",
        data_path="C:\\Terminal",
        login=91570948,
        server="LiteFinance-MT5-Demo",
        company="LiteFinance Global LLC",
        account=91570948,
        connected=True,
        version="5.0",
        build=4000,
    )
    monkeypatch.setattr(MT5Live, "account_info", lambda self: account)
    monkeypatch.setattr(MT5Live, "terminal_info", lambda self: terminal)

    first = adapter.connection_fingerprint()
    second = adapter.connection_fingerprint()
    assert first == second
    assert len(first) == 64

    monkeypatch.setattr(
        MT5Live,
        "terminal_info",
        lambda self: TerminalInfo(
            terminal_path=terminal.terminal_path,
            data_path=terminal.data_path,
            login=account.login,
            server="LiteFinance-MT5-Demo-OTHER",
            company=terminal.company,
            account=account.login,
            connected=True,
            version=terminal.version,
            build=terminal.build,
        ),
    )
    assert adapter.connection_fingerprint() != first
