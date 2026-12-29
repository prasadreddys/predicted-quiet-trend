import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from adapter import build_order_payload, normalize_symbol

PLAN = {
    "symbol": "BTC", "side": "long", "units": 0.2,
    "reference_price": 100000.0, "stop_price": 99200.0,
    "take_profit_price": 101600.0,
    "client_order_id": "mf1.abcdef12.1", "paper_only": True,
}


def test_long_payload_decimal_strings():
    p = build_order_payload(PLAN, equity=100000)
    assert p == {
        "client_order_id": "mf1.abcdef12.1", "symbol": "BTC-USD",
        "asset_class": "crypto", "side": "buy", "qty": "0.2",
        "type": "market", "time_in_force": "gtc",
    }
    assert isinstance(p["qty"], str)


def test_symbol_normalize():
    assert normalize_symbol("eth") == "ETH-USD"
    assert normalize_symbol("SOL-USD") == "SOL-USD"


def test_short_refused_until_verified():
    try:
        build_order_payload({**PLAN, "side": "short"}, equity=100000)
        raise AssertionError("short accepted without verification")
    except ValueError:
        pass
    p = build_order_payload({**PLAN, "side": "short"},
                            equity=100000, allow_short=True)
    assert p["side"] == "sell"


def test_opening_cap_25pct():
    try:
        build_order_payload({**PLAN, "units": 0.3}, equity=100000)
        raise AssertionError("over-cap order accepted")
    except ValueError:
        pass


def test_no_unconfirmed_stop_fields_sent():
    p = build_order_payload(PLAN, equity=100000)
    assert "stop_price" not in p and "take_profit_price" not in p


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"{len(tests)} passed")
