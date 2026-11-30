"""Long-only trend following with pyramiding (rules unchanged from the original study).

Entry, all on the signal day's close (filled at the next open):
  EMA 10 > EMA 50, close > EMA 200, close above the highest high of the previous 10 days,
  14-day ATR above 0.8% of price, Stochastic RSI below 0.8 (not overextended).
Risk: 2% of equity; initial stop one ATR below the fill.
Pyramid: each time the close reaches another +1R, add one more unit (the same size as
the first) at the next open and raise the stop by 1R (the first raise moves it to break-even).
Exit: the stop, as a real stop order (gaps fill at the open).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from backtest_engine import Strategy
from backtest_engine import indicators as ind


def trend_signals(frame: pd.DataFrame, fast=10, slow=50, long=200, breakout=10, atr_window=14, min_atr_pct=0.008, max_stoch=0.8):
    c, h, lo = frame.close, frame.high, frame.low
    atr = ind.atr(h, lo, c, atr_window)
    sig = (
        (ind.ema(c, fast) > ind.ema(c, slow))
        & (c > ind.ema(c, long))
        & (c > ind.rolling_high(h, breakout))
        & (atr / c > min_atr_pct)
        & (ind.stoch_rsi(c, 14) < max_stoch)
    )
    return sig.fillna(False).to_numpy(bool), atr.to_numpy()


class TrendPyramid(Strategy):
    name = "trend_pyramid"

    def __init__(self, risk_per_trade=0.02, stop_atr=1.0, pyramid=True, **signal_kwargs):
        self.risk_per_trade = risk_per_trade
        self.stop_atr = stop_atr
        self.pyramid = pyramid
        self.signal_kwargs = signal_kwargs

    def init(self, bars):
        self.signal, self.atr = trend_signals(bars.frame, **self.signal_kwargs)
        self.close = bars.frame.close.to_numpy()
        self._unit = 0.0
        self._level = 0

    def on_bar(self, i, ctx):
        pos = ctx.position
        if pos.is_flat:
            a = self.stop_atr * self.atr[i]
            if self.signal[i] and a > 0:
                qty = ctx.size_by_risk(self.risk_per_trade * ctx.equity, a)
                if ctx.enter(+1, qty, stop_offset=a):
                    self._unit = qty
                    self._level = 0
            return
        if not self.pyramid:
            return
        r = pos.risk_per_unit
        if self.close[i] >= pos.entry_price + (self._level + 1) * r:
            # Another +1R: add a unit and raise the stop by 1R (first raise = break-even).
            ctx.add(self._unit, stop=pos.entry_price + self._level * r)
            self._level += 1
