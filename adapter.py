#!/usr/bin/env python3
"""Predicted.gg order-payload adapter, prepared 29 Dec 2026 evening.

Pure functions only: no network, no keys, no orders. Built from the
official contract recorded in CONNECTOR-TEST-PREP-2026-12-29.md
(predicted.gg/skill.md, read 29 Dec 2026):

  POST /v1/orders {client_order_id, symbol e.g. BTC-USD,
  asset_class crypto, side buy, qty decimal string, type market,
  time_in_force gtc}. Amounts/prices are decimal strings.
  Opening order capped at 25% of equity.

Unknowns kept as hard stops, not guesses:
- Whether sell-to-open (short) is accepted for crypto spot is
  unverified, so short plans are refused unless allow_short=True
  is passed after the venue check.
- Stop/target prices have no confirmed order fields, so they are
  NOT sent. Exits stay bot-managed until the docs confirm fields.
"""
from decimal import Decimal, ROUND_DOWN

MAX_OPENING_FRACTION = Decimal("0.25")


def normalize_symbol(symbol):
    s = symbol.strip().upper()
    if not s:
        raise ValueError("empty symbol")
    return s if "-" in s else f"{s}-USD"


def _decimal_str(value, places=8):
    q = Decimal(1).scaleb(-places)
    d = Decimal(str(value)).quantize(q, rounding=ROUND_DOWN)
    if d <= 0:
        raise ValueError("quantity rounds to zero")
    return format(d.normalize(), "f")


def build_order_payload(plan, equity, allow_short=False):
    """Turn a main.plan_order dict into a POST /v1/orders body.

    Raises ValueError on anything unverified or over the caps, so a
    bad plan fails locally instead of at the venue.
    """
    side = plan["side"]
    if side == "long":
        venue_side = "buy"
    elif side == "short":
        if not allow_short:
            raise ValueError(
                "short refused: sell-to-open unverified for crypto; "
                "confirm on venue before allow_short=True")
        venue_side = "sell"
    else:
        raise ValueError(f"unknown side {side!r}")

    units = Decimal(str(plan["units"]))
    price = Decimal(str(plan["reference_price"]))
    notional = units * price
    cap = Decimal(str(equity)) * MAX_OPENING_FRACTION
    if notional > cap:
        raise ValueError(
            f"opening notional {notional} over 25% equity cap {cap}")

    return {
        "client_order_id": plan["client_order_id"],
        "symbol": normalize_symbol(plan["symbol"]),
        "asset_class": "crypto",
        "side": venue_side,
        "qty": _decimal_str(units),
        "type": "market",
        "time_in_force": "gtc",
    }
