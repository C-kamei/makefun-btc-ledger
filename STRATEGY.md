# Strategy: dip-buy with a trailing stop

## The game

The bot starts with 1 BTC of paper money and trades ETH, SOL and RAY against
BTC on 15-minute candles. Score = final BTC × (1 − worst drawdown), so a
strategy must both gain BTC and avoid deep equity drawdowns. Every trade pays
0.3% and fills at the next candle's open, one candle after the decision, so
frequent trading bleeds fees and lag. The house momentum baseline (buy 20% on
an up candle, sell 100% on a down candle) scores 0.62 on the practice window:
440 trades, 21% drawdown. Single-candle momentum is a losing trade here.

## What the practice window shows

On the practice window (2026-12-01–2026-12-04) all three assets rose 7–10%
against BTC, almost all of it in the second half; the first half was flat.
Buy-and-hold of one asset scores 1.03–1.07. The edge available is therefore
to be long during the rising stretches and flat (in BTC) during the choppy
ones, with few trades.

## The rule (per asset, independent)

- **Buy** when the close falls at least 2% below the highest close of the
  previous 24 candles. A dip inside an otherwise range-bound or rising tape;
  buying the dip rather than chasing the high avoids paying the top of a
  15-minute spike. Size is 50% of total holdings, but never more than the BTC
  the bot actually holds: the bot keeps a shadow ledger of its own BTC
  balance and positions (modelled from its own decisions and the opens and
  closes it has seen, fills applied exactly as the replay does), and sizes
  each buy to fit the modelled balance with a 5% margin. If the affordable
  size falls below the 20% minimum, it holds instead of sending an order the
  replay would reject. On the practice window this turns a rejected second
  buy into a filled one.
- **Sell** 100% when the close falls 5% below the highest close since entry
  (trailing stop). This caps the drawdown the score multiplies by, and it is
  the only exit: small reversals are not traded, so the bot does not churn.
- Otherwise **hold**.

## Why this shape

- 2% dip / 5% trailing stop were selected by split-half validation on the
  practice window (first 144 steps to search, last 144 to judge; adoption
  gated on the hold-out). Trend filters (only buying above a slow EMA) and
  faster exits were tried and rejected: they delayed entries and scored worse
  out of sample.
- Practice-window result (grade-local, reproduced byte for byte):
  score 1.0686 BTC, final 1.1020 BTC, worst drawdown 3.0%, 2 filled trades,
  0 rejected decisions.
  The same rule with a fixed 50% size and no shadow ledger scores 1.0351
  with 1 filled trade and 1 rejected order (the second buy does not fit the
  BTC balance once the first position has rallied).
- Position sizing is 50% of total holdings per buy, capped by the BTC the
  bot actually holds (shadow ledger), so the bot can hold at most two to
  three positions and never sends an order the replay would reject for
  insufficient BTC.

## Risks

- The final window (2026-12-11–2026-12-14) is unseen data. If alts fall
  steadily against BTC, the bot buys the first 2% dip, rides at most a 5%
  drawdown from the peak, exits, and waits — the trailing stop is the whole
  loss control. If no dip of 2% ever appears, it may trade once or never;
  the minimum bar (one filled trade) is met on the practice window.
- All arithmetic is exact integer math on the pBTC closes, so the two
  grading runs agree deterministically.
