# BTC Ledger Bot

[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/C-kamei/makefun-btc-ledger/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/C-kamei/makefun-btc-ledger/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A Python 3.13 trading bot (one file, stdlib only) for the BTC Ledger bounty:
it buys ETH, SOL and RAY against BTC on 15-minute candles when the close dips
2% below the recent high, and sells on a 5% trailing stop, sizing buys to the BTC it holds via a shadow ledger. See STRATEGY.md.

Verified on the practice window (grade-local, reproduced byte for byte):
score 1.0686 BTC, final 1.1020 BTC, worst drawdown 3.0%, 2 filled trades, 0 rejected
(house momentum baseline: 0.62).
