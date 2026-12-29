#!/usr/bin/env python3
"""Predicted.gg crypto race bot - local prep build, dry-run by default.

Paper-only race: predicted-crypto-week-02, $250/50, closes
2027-01-04 21:54 UTC (5 Jan 03:24 IST). Scoring is MPPM(gamma=10)
over UTC daily splits; paid places need MPPM > 0. Strategy goal is
small, steady, controlled splits, not a big win.

Safety: this file never places a live order by itself. The venue
contract was confirmed on 29 Dec 2026 (POST /v1/orders, decimal
string qty, BTC-USD symbols, 25% opening cap); adapter.py turns a
plan into that payload and refuses anything unverified. Live mode
still refuses to run from this entrypoint: orders are placed by the
operator loop with the agent key from the environment, never from
code or repo, and every race order carries mf1.<commit8>.<n>.
"""
import json
import math
import os
import shutil
import sys
from dataclasses import dataclass, field

RACE_END_UTC = "2027-01-04T21:54:00Z"
MIN_WINDOW_FILLS = 10
MIN_TAG_RATIO = 0.80


@dataclass
class RiskConfig:
    risk_per_trade: float = 0.004      # 0.4% of paper equity
    max_open_positions: int = 2
    daily_loss_limit: float = 0.01     # stop for the UTC day at -1%
    total_loss_limit: float = 0.03     # stop for the race at -3%
    stop_pct: float = 0.008            # hard stop distance
    take_profit_pct: float = 0.016     # 2R target
    max_trades_per_day: int = 6


@dataclass
class BotState:
    equity: float = 10000.0
    day_start_equity: float = 10000.0
    race_start_equity: float = 10000.0
    fills: int = 0
    tagged_orders: int = 0
    accepted_orders: int = 0
    trades_today: int = 0
    open_positions: dict = field(default_factory=dict)
    order_counter: int = 0
    halted: bool = False
    halt_reason: str = ""


def ema(values, period):
    if len(values) < period:
        return None
    k = 2.0 / (period + 1)
    out = sum(values[:period]) / period
    for v in values[period:]:
        out = v * k + out * (1 - k)
    return out


def realised_vol(closes, window=24):
    if len(closes) < window + 1:
        return None
    rets = [math.log(closes[i] / closes[i - 1]) for i in range(len(closes) - window, len(closes))]
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / len(rets)
    return math.sqrt(var)


def signal(closes):
    """Trend filter + pullback entry. Returns 'long', 'short', or None.

    Trade only with the slow trend (EMA50 slope via EMA20 vs EMA50),
    enter when price pulls back toward EMA20 and turns back.
    No counter-trend, no averaging down, no martingale.
    """
    if len(closes) < 60:
        return None
    fast = ema(closes, 20)
    slow = ema(closes, 50)
    fast_prev = ema(closes[:-1], 20)
    price, prev = closes[-1], closes[-2]
    if fast is None or slow is None or fast_prev is None:
        return None
    vol = realised_vol(closes)
    if vol is None or vol == 0:
        return None
    # Skip disorderly tape: one-bar move beyond 4x recent vol.
    if abs(math.log(price / prev)) > 4 * vol:
        return None
    if fast > slow and prev <= fast_prev and price > fast:
        return "long"
    if fast < slow and prev >= fast_prev and price < fast:
        return "short"
    return None


def position_size(equity, price, cfg):
    """Fixed-fractional size from stop distance. Returns units."""
    if equity <= 0 or price <= 0:
        return 0.0
    risk_usd = equity * cfg.risk_per_trade
    stop_distance = price * cfg.stop_pct
    return risk_usd / stop_distance


def client_order_id(commit8, n):
    if len(commit8) != 8 or not all(c in "0123456789abcdef" for c in commit8.lower()):
        raise ValueError("commit8 must be 8 hex chars")
    return f"mf1.{commit8.lower()}.{n}"


def check_halts(state, cfg):
    if state.halted:
        return state.halt_reason
    if state.equity <= state.day_start_equity * (1 - cfg.daily_loss_limit):
        state.halted, state.halt_reason = True, "daily loss limit"
    elif state.equity <= state.race_start_equity * (1 - cfg.total_loss_limit):
        state.halted, state.halt_reason = True, "total loss limit"
    return state.halt_reason if state.halted else ""


def plan_order(state, cfg, symbol, closes, commit8):
    """Return an order dict or None. Pure function, no network."""
    if check_halts(state, cfg):
        return None
    if state.trades_today >= cfg.max_trades_per_day:
        return None
    if symbol in state.open_positions:
        return None
    if len(state.open_positions) >= cfg.max_open_positions:
        return None
    side = signal(closes)
    if side is None:
        return None
    price = closes[-1]
    units = position_size(state.equity, price, cfg)
    if units <= 0:
        return None
    state.order_counter += 1
    stop = price * (1 - cfg.stop_pct) if side == "long" else price * (1 + cfg.stop_pct)
    target = price * (1 + cfg.take_profit_pct) if side == "long" else price * (1 - cfg.take_profit_pct)
    return {
        "symbol": symbol,
        "side": side,
        "units": round(units, 8),
        "reference_price": price,
        "stop_price": round(stop, 8),
        "take_profit_price": round(target, 8),
        "client_order_id": client_order_id(commit8, state.order_counter),
        "paper_only": True,
    }


def plan_payload(state, cfg, symbol, closes, commit8):
    """Plan an order and build its venue payload, or return None.

    Long-only: spot sell-to-open was refused by the venue check, so
    short plans never reach the adapter. The payload carries the
    mf1.<commit8>.<n> tag and respects the 25% opening cap.
    """
    from adapter import build_order_payload

    order = plan_order(state, cfg, symbol, closes, commit8)
    if order is None or order["side"] != "long":
        return None
    return build_order_payload(order, equity=state.equity)


def tag_ratio(state):
    if state.accepted_orders == 0:
        return 1.0
    return state.tagged_orders / state.accepted_orders


def copy_predicted_json(src="PREDICTED.json", dst="/output/PREDICTED.json"):
    """Deliverable: entrypoint copies PREDICTED.json to /output."""
    if not os.path.exists(src):
        return False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)
    return True


def main(argv):
    copied = copy_predicted_json()
    print(json.dumps({
        "race": "predicted-crypto-week-02",
        "race_end_utc": RACE_END_UTC,
        "mode": "dry-run",
        "predicted_json_copied": copied,
        "min_window_fills": MIN_WINDOW_FILLS,
        "min_tag_ratio": MIN_TAG_RATIO,
    }))
    if os.environ.get("PREDICTED_LIVE") == "1":
        if os.environ.get("PREDICTED_API_CONFIRMED") != "1":
            print("REFUSED: API shape unconfirmed. Sign in, read docs, "
                  "then set PREDICTED_API_CONFIRMED=1.", file=sys.stderr)
            return 2
        if not os.environ.get("PREDICTED_API_KEY"):
            print("REFUSED: PREDICTED_API_KEY not set (env only, never commit).",
                  file=sys.stderr)
            return 2
        print("REFUSED: live adapter not wired until sign-in confirms "
              "instruments, spreads and order fields.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
