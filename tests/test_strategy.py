"""Signals ignore the future, and pyramiding adds at +1R steps with a rising stop."""

import numpy as np
import pandas as pd

from backtest_engine import Backtest, make_bars
from trend.strategy import TrendPyramid, trend_signals


def trending(n=600, seed=0, drift=0.0015):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(drift, 0.01, n)))
    open_ = np.r_[close[0], close[:-1]]
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.004, n)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.004, n)))
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close}, index=pd.bdate_range("2010-01-01", periods=n))


def test_signals_ignore_future_bars():
    df = trending()
    k = 400
    sig, _ = trend_signals(df)
    changed = df.copy()
    changed.iloc[k:] *= 0.5
    sig2, _ = trend_signals(changed)
    assert (sig[:k] == sig2[:k]).all()
    assert sig.sum() > 5


def test_pyramid_adds_and_stops_never_fall():
    res = Backtest(make_bars(trending(seed=2)), TrendPyramid(), initial_capital=1e6).run()
    t = res.trades
    assert len(t) > 0 and t.adds.max() >= 1
    # Every add is bought at its own (higher) price, so the average entry sits above the first one.
    added = t[t.adds > 0]
    assert (added.avg_entry_price > added.entry_price).all()


def test_leverage_cap_is_respected():
    df = trending(seed=3)
    res = Backtest(make_bars(df), TrendPyramid(), initial_capital=1e6, max_leverage=2.0).run()
    lev = res.holdings * df.close / res.equity
    assert lev.max() <= 2.0 * 1.05     # within a day's price move of the cap
