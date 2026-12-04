# BTC Ledger bot: dip-buy with a trailing stop, in Python 3.13 standard library only.
#
# Strategy (see STRATEGY.md): per asset, independently,
#   - buy 50% of total holdings when the close falls at least 2% below the
#     highest close of the previous 24 candles (a dip in an otherwise
#     range-bound or rising tape);
#   - sell 100% when the close falls 5% below the highest close since entry
#     (trailing stop, caps the drawdown the score multiplies by);
#   - otherwise hold.
# All comparisons are exact integer arithmetic on the pBTC closes, so the two
# grading runs agree bit for bit. No floats, no randomness, no network, no
# state beyond the closes seen so far.
#
# The protocol (agent-fun/btc-ledger/v1), one JSON object per line each way:
#   - In: {"asset":"ETH","t":<close ms>,"open":"...","high":"...","low":"...","close":"...","volume":"0"}
#     Prices are decimal integer strings in pBTC per whole unit.
#   - Out: {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}
#     (N a whole number 20 to 100). Exactly one answer per input line, flushed
#     at once, until stdin ends, then exit.
#
# Fill inference (the replay fills an order at the asset's next candle open):
# an order decided on a line closing at t has filled by the time the asset's
# next line arrives iff that line closes at exactly t + 15 minutes. A buy
# that filled leaves the bot holding the asset; a sell that filled leaves it
# holding none. Anything else (a missing candle, the last step) leaves the
# position unchanged. The bot never tracks the BTC balance: buys are sized at
# 50% of total holdings, so at most three positions are open and a rejected
# buy (insufficient BTC) is rare; a rejected order only costs the trade.

import json
import sys

STEP_MS = 15 * 60_000
WINDOW = 25          # closes looked back for the recent high (24 before this one)
DIP_NUM = 98         # buy when close * 100 < recent_high * 98  (2% below the high)
TRAIL_NUM = 95       # sell when close * 100 < peak_since_entry * 95  (5% trailing stop)
BUY_PCT = 50
SELL_PCT = 100
HOLD = {"action": "hold"}


class AssetView:
    def __init__(self):
        self.closes = []
        self.held = False
        self.pending = None  # (side, t) of the order decided on the last line
        self.peak_close = None

    def update_fill(self, t):
        """Apply the fill of the pending order, if the next line proves it."""
        if self.pending is not None and t == self.pending[1] + STEP_MS:
            self.held = self.pending[0] == "buy"
            if self.held:
                # The order filled at this candle's open; the last close seen
                # is the starting point for the trailing stop.
                self.peak_close = self.closes[-1] if self.closes else None
        self.pending = None

    def note(self, close):
        self.closes.append(close)
        if self.held and self.peak_close is not None and close > self.peak_close:
            self.peak_close = close


views = {}


def decide(line):
    """One decision for one candle line."""
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return HOLD
    if not isinstance(c, dict):
        return HOLD
    asset, t, close = c.get("asset"), c.get("t"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return HOLD
    if not (isinstance(close, str) and close.isascii() and close.isdigit()):
        return HOLD
    if len(close) > 20:
        return HOLD
    view = views.setdefault(asset, AssetView())
    view.update_fill(t)
    k = int(close)
    view.note(k)
    if view.held and view.peak_close is not None:
        if k * 100 < view.peak_close * TRAIL_NUM:
            view.pending = ("sell", t)
            return {"action": "sell", "pct": SELL_PCT}
    if len(view.closes) < WINDOW:
        return HOLD
    recent_high = max(view.closes[-WINDOW:-1])
    if k * 100 < recent_high * DIP_NUM and not view.held:
        view.pending = ("buy", t)
        return {"action": "buy", "pct": BUY_PCT}
    return HOLD


def main():
    """Answer every line on stdin with one decision line on stdout, flushed
    at once, until end of input."""
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
