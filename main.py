# BTC Ledger bot: dip-buy with a trailing stop, in Python 3.13 standard library only.
#
# Strategy (see STRATEGY.md): per asset, independently,
#   - buy when the close falls at least 2% below the highest close of the
#     previous 24 candles (a dip in an otherwise range-bound or rising tape),
#     sized to 50% of total holdings but never more than the BTC the bot
#     actually holds (see the shadow ledger below);
#   - sell 100% when the close falls 5% below the highest close since entry
#     (trailing stop, caps the drawdown the score multiplies by);
#   - otherwise hold.
# All comparisons are exact integer arithmetic on the pBTC closes, so the two
# grading runs agree bit for bit. No floats, no randomness, no network.
#
# Shadow ledger: the replay never tells the bot its BTC balance or total
# holdings, but a buy of N% of total holdings is rejected when it exceeds the
# BTC balance. The bot therefore keeps its own ledger: it models the BTC
# balance and every position from its own decisions and the opens and closes
# it has seen, applying each fill exactly as the replay does (a fill happens
# at the next candle's open, with the 0.3% fee). Buys are sized from the
# modelled balance with a 5% safety margin, so an order the bot sends is one
# the replay accepts; if the affordable size falls below the 20% minimum,
# the bot holds instead of sending an order it knows would be rejected.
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
# position unchanged.

import json
import sys

PBTC = 10 ** 12
STEP_MS = 15 * 60_000
WINDOW = 25          # closes looked back for the recent high (24 before this one)
DIP_NUM = 98         # buy when close * 100 < recent_high * 98  (2% below the high)
TRAIL_NUM = 95       # sell when close * 100 < peak_since_entry * 95  (5% trailing stop)
BUY_TARGET_PCT = 50  # target size, percent of total holdings
SELL_PCT = 100
HOLD = {"action": "hold"}


def value(qty, price):
    return (qty * price) // PBTC


def after_fee(x):
    return (x * 9970) // 10000


# The shadow ledger: the bot's model of its own balances, updated only from
# its own decisions and the lines it has seen.
ledger_btc = PBTC
ledger_qty = {"ETH": 0, "SOL": 0, "RAY": 0}
ledger_latest = {}


def total_holdings():
    e = ledger_btc
    for a, q in ledger_qty.items():
        if q > 0:
            e += value(q, ledger_latest[a])
    return e


class AssetView:
    def __init__(self):
        self.closes = []
        self.held = False
        # (side, t, amount): a buy's spend in pBTC, or a sell's quantity.
        self.pending = None
        self.peak_close = None

    def apply_fill(self, t, open_):
        """Apply the fill of the pending order, if this line proves it filled:
        the order decided at t0 fills at the next candle's open, so the next
        line for this asset closes at exactly t0 + 15 minutes. A line that
        closes later means the asset had no candle at the next step and the
        order was rejected, so the pending order is just dropped."""
        global ledger_btc
        if self.pending is None:
            return
        side, t0, amount = self.pending
        self.pending = None
        if t != t0 + STEP_MS:
            return
        if side == "buy":
            qty = (after_fee(amount) * PBTC) // open_
            if qty == 0:
                return
            ledger_btc -= amount
            ledger_qty[self.asset] += qty
            self.held = True
            # The order filled at this candle's open; the last close seen is
            # the starting point for the trailing stop.
            self.peak_close = self.closes[-1] if self.closes else None
        else:
            gross = value(amount, open_)
            ledger_btc += after_fee(gross)
            ledger_qty[self.asset] -= amount
            self.held = False

    def note(self, close):
        self.closes.append(close)
        if self.held and self.peak_close is not None and close > self.peak_close:
            self.peak_close = close


views = {}


def decide(line):
    """One decision for one candle line."""
    global ledger_btc
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return HOLD
    if not isinstance(c, dict):
        return HOLD
    asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return HOLD
    if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
            and isinstance(close, str) and close.isascii() and close.isdigit()):
        return HOLD
    if len(open_) > 20 or len(close) > 20:
        return HOLD
    view = views.setdefault(asset, AssetView())
    view.asset = asset
    view.apply_fill(t, int(open_))
    k = int(close)
    ledger_latest[asset] = k
    view.note(k)
    if view.held and view.peak_close is not None:
        if k * 100 < view.peak_close * TRAIL_NUM:
            view.pending = ("sell", t, ledger_qty[asset])
            return {"action": "sell", "pct": SELL_PCT}
    if len(view.closes) < WINDOW:
        return HOLD
    recent_high = max(view.closes[-WINDOW:-1])
    if k * 100 < recent_high * DIP_NUM and not view.held:
        e = total_holdings()
        want = e * BUY_TARGET_PCT // 100
        # BTC still reserved by other assets' buys that have not filled yet.
        reserved = sum(v.pending[2] for v in views.values()
                       if v.pending is not None and v.pending[0] == "buy")
        affordable = ledger_btc - reserved
        spend = min(want, affordable * 95 // 100)
        pct = spend * 100 // e
        if pct < 20:
            return HOLD
        view.pending = ("buy", t, spend)
        return {"action": "buy", "pct": pct}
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
