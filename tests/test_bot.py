import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from main import (BotState, RiskConfig, check_halts, client_order_id,
                  plan_order, position_size, signal, tag_ratio)

CFG = RiskConfig()


def uptrend_pullback():
    closes = [100 + i * 0.5 for i in range(70)]
    closes[-2] = closes[-3] - 4.0   # pullback below fast EMA
    closes[-1] = closes[-3] + 1.0   # turn back up through it
    return closes


def test_tag_format():
    assert client_order_id("ABCDEF12", 3) == "mf1.abcdef12.3"
    try:
        client_order_id("xyz", 1)
        raise AssertionError("bad commit8 accepted")
    except ValueError:
        pass


def test_size_risk_bounded():
    units = position_size(10000, 100, CFG)
    assert abs(units * 100 * CFG.stop_pct - 40.0) < 1e-9  # 0.4% of 10k


def test_signal_needs_history():
    assert signal([100.0] * 10) is None


def test_plan_order_tagged_and_capped():
    state = BotState()
    order = plan_order(state, CFG, "BTC", uptrend_pullback(), "abcdef12")
    if order is not None:
        assert order["client_order_id"] == "mf1.abcdef12.1"
        assert order["paper_only"] is True
        assert order["stop_price"] < order["reference_price"] < order["take_profit_price"]
    state.trades_today = CFG.max_trades_per_day
    assert plan_order(state, CFG, "ETH", uptrend_pullback(), "abcdef12") is None


def test_no_duplicate_symbol():
    state = BotState(open_positions={"BTC": {}})
    assert plan_order(state, CFG, "BTC", uptrend_pullback(), "abcdef12") is None


def test_daily_halt():
    state = BotState(equity=9890.0)
    assert check_halts(state, CFG) == "daily loss limit"
    assert plan_order(state, CFG, "BTC", uptrend_pullback(), "abcdef12") is None


def test_total_halt():
    state = BotState(equity=9690.0, day_start_equity=9700.0)
    assert check_halts(state, CFG) == "total loss limit"


def test_tag_ratio():
    state = BotState(accepted_orders=10, tagged_orders=10)
    assert tag_ratio(state) == 1.0


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"{len(tests)} passed")
