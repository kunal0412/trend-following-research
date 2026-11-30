"""Trend following with pyramiding: S&P 500 study plus a check on seven other markets.

Writes results/REPORT.md, charts and summary.json.  Run:  python run_trend.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from backtest_engine import Backtest, Bps, Slippage, analytics, make_bars, metrics  # noqa: E402
from backtest_engine import plotting as pl  # noqa: E402
from trend.data import load_all, market  # noqa: E402
from trend.strategy import TrendPyramid  # noqa: E402

OUT = Path(__file__).parent / "results"

# ---- Assumptions ---------------------------------------------------------------
CAPITAL = 1_000_000
MAX_LEVERAGE = 2.0                 # notional / equity cap (futures-style account)
COSTS = dict(costs=Bps(1.0), slippage=Slippage(bps=5.0))   # 1 bp fee + 5 bp slippage per fill
IS_FRACTION = 0.7
MARKETS = ["S&P500", "NASDAQ", "DAX", "FTSE100", "Nikkei225", "NIFTY50", "Gold", "Crude Oil (WTI)"]

# What the original code (quant-research-portfolio, sp500-trend-pyramiding) printed on this file.
ORIGINAL = {"trades": 87, "win_rate": 0.310, "cagr": 0.3085, "sharpe": 0.710, "max_dd": -0.1268}


def stats(res, start=None, end=None) -> dict:
    eq, ses, tr = res.equity, res.bars.session, res.trades
    if start or end:
        t0 = pd.Timestamp(start) if start else eq.index[0]
        t1 = pd.Timestamp(end) if end else eq.index[-1] + pd.Timedelta(days=1)
        keep = (eq.index >= t0) & (eq.index < t1)
        eq, ses = eq[keep], ses[keep]
        tr = tr[(tr.entry_time >= t0) & (tr.entry_time < t1)]
    daily = metrics.daily_equity(eq, ses)
    rets = daily.pct_change().dropna()
    held = res.holdings.reindex(eq.index)
    lev = (held * res.bars.frame.close.reindex(eq.index) / eq)
    return {
        "trades": int(len(tr)), "win_rate": float((tr.net_pnl > 0).mean()) if len(tr) else math.nan,
        "exp_r": float(tr.r_net.mean()) if len(tr) else math.nan,
        "cagr": metrics.cagr(daily), "sharpe": metrics.sharpe(rets), "max_dd": metrics.max_drawdown(eq),
        "exposure": float((held != 0).mean()), "avg_leverage": float(lev[lev > 0].mean()) if (lev > 0).any() else 0.0,
    }


def hold(close: pd.Series, start=None, end=None) -> dict:
    c = close
    if start or end:
        c = c[(c.index >= pd.Timestamp(start or c.index[0])) & (c.index < pd.Timestamp(end or c.index[-1] + pd.Timedelta(days=1)))]
    return {"cagr": metrics.cagr(c), "sharpe": metrics.sharpe(c.pct_change().dropna()), "max_dd": metrics.max_drawdown(c)}


def f(x, kind="pct"):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{100 * x:.1f}%" if kind == "pct" else f"{x:.2f}" if kind == "num" else f"{x:+.2f}"


def table(rows, cols):
    out = ["| " + " | ".join(h for _, h in cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    out += ["| " + " | ".join(str(r[k]) for k, _ in cols) + " |" for r in rows]
    return "\n".join(out)


def main():
    OUT.mkdir(exist_ok=True)
    allm = load_all()
    sp = market(allm, "S&P500")
    bars = make_bars(sp)
    run = lambda b, strat=None, **kw: Backtest(b, strat or TrendPyramid(), initial_capital=CAPITAL, **kw).run()  # noqa: E731

    steps = [
        ("New engine, no cap,\nno costs", run(bars)),
        ("+ leverage capped\nat 2x", run(bars, max_leverage=MAX_LEVERAGE)),
        ("+ costs and\nslippage", run(bars, max_leverage=MAX_LEVERAGE, **COSTS)),
    ]
    final = steps[-1][1]
    step_rows = [{"label": "Original code, as reported", "trades": ORIGINAL["trades"], "win": f(ORIGINAL["win_rate"]),
                  "cagr": f(ORIGINAL["cagr"]), "sharpe": f(ORIGINAL["sharpe"], "num"), "mdd": f(ORIGINAL["max_dd"]), "lev": "unknown"}]
    vals = [ORIGINAL["cagr"]]
    for label, res in steps:
        s = stats(res)
        step_rows.append({"label": label.replace("\n", " "), "trades": s["trades"], "win": f(s["win_rate"]), "cagr": f(s["cagr"]),
                          "sharpe": f(s["sharpe"], "num"), "mdd": f(s["max_dd"]), "lev": f"{s['avg_leverage']:.2f}x"})
        vals.append(s["cagr"])
    bh = hold(sp.close)
    step_rows.append({"label": "Buy and hold S&P 500 (price only)", "trades": 1, "win": "", "cagr": f(bh["cagr"]),
                      "sharpe": f(bh["sharpe"], "num"), "mdd": f(bh["max_dd"]), "lev": "1.00x"})

    fig, ax = plt.subplots(figsize=(9, 3.8), constrained_layout=True)
    labels = ["Original code,\nas reported"] + [s[0] for s in steps] + ["Buy and hold\nS&P 500"]
    vals_all = vals + [bh["cagr"]]
    ax.bar(range(len(vals_all)), [100 * v for v in vals_all], color=[pl.LINES[1] if k == 0 else pl.MUTED if k == len(vals_all) - 1 else pl.LINES[0] for k in range(len(vals_all))])
    for k, v in enumerate(vals_all):
        ax.annotate(f"{100 * v:.1f}%", (k, 100 * v), ha="center", va="bottom", fontsize=9)
    ax.set_xticks(range(len(vals_all)))
    ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_ylabel("CAGR %")
    ax.set_title("S&P 500 trend following: CAGR at each step, 2000–2026", loc="left", fontsize=12)
    pl._style(ax)
    fig.savefig(OUT / "steps.png", dpi=150)
    plt.close(fig)

    days = pd.DatetimeIndex(bars.session.unique())
    split = days[int(len(days) * IS_FRACTION)]
    split_rows = []
    for label, a, b in (("Full period", None, None), ("In-sample", None, split), ("Out-of-sample", split, None)):
        s, h = stats(final, a, b), hold(sp.close, a, b)
        split_rows.append({"label": label, "trades": s["trades"], "cagr": f(s["cagr"]), "sharpe": f(s["sharpe"], "num"),
                           "mdd": f(s["max_dd"]), "exp": f(s["exp_r"], "r"), "bh": f(h["cagr"]), "bhs": f(h["sharpe"], "num"), "bhdd": f(h["max_dd"])})

    pl.plot_equity({"Trend pyramid (2x cap, after costs)": final.daily_equity(), "Buy and hold": sp.close},
                   "S&P 500: trend following with pyramiding vs buy and hold", log=True, path=str(OUT / "equity_sp500.png"))
    pl.plot_r_distribution(final.trades, "S&P 500: trade results after costs (R)", path=str(OUT / "r_distribution.png"))

    # Same rules, other markets
    mrows, chart = [], []
    for name in MARKETS:
        m = market(allm, name)
        b = make_bars(m)
        s, h = stats(run(b, max_leverage=MAX_LEVERAGE, **COSTS)), hold(m.close)
        mrows.append({"market": name, "period": f"{m.index[0].year}–{m.index[-1].year}", "trades": s["trades"], "win": f(s["win_rate"]),
                      "exp": f(s["exp_r"], "r"), "cagr": f(s["cagr"]), "sharpe": f(s["sharpe"], "num"), "mdd": f(s["max_dd"]),
                      "expo": f(s["exposure"]), "bh": f(h["cagr"]), "bhs": f(h["sharpe"], "num")})
        chart.append((name, s["sharpe"], h["sharpe"]))
    fig, ax = plt.subplots(figsize=(9, 3.8), constrained_layout=True)
    x = range(len(chart))
    ax.bar([k - 0.2 for k in x], [c[1] for c in chart], width=0.4, color=pl.LINES[0], label="Trend pyramid, after costs")
    ax.bar([k + 0.2 for k in x], [c[2] for c in chart], width=0.4, color=pl.MUTED, label="Buy and hold")
    ax.set_xticks(list(x))
    ax.set_xticklabels([c[0] for c in chart], fontsize=8.5)
    ax.axhline(0, color=pl.MUTED, linewidth=0.8)
    ax.set_ylabel("Sharpe ratio")
    ax.set_title("Same rules on eight markets: Sharpe ratio", loc="left", fontsize=12)
    ax.legend(frameon=False, fontsize=9)
    pl._style(ax)
    fig.savefig(OUT / "markets.png", dpi=150)
    plt.close(fig)

    # Stop width sensitivity (reported, not used to pick a winner)
    srows = []
    for k in (1.0, 1.5, 2.0, 3.0):
        sharpes = []
        for name in MARKETS:
            sharpes.append(stats(run(make_bars(market(allm, name)), TrendPyramid(stop_atr=k), max_leverage=MAX_LEVERAGE, **COSTS))["sharpe"])
        s = stats(run(bars, TrendPyramid(stop_atr=k), max_leverage=MAX_LEVERAGE, **COSTS))
        srows.append({"k": f"{k:g} ATR", "trades": s["trades"], "win": f(s["win_rate"]), "cagr": f(s["cagr"]), "sharpe": f(s["sharpe"], "num"),
                      "mdd": f(s["max_dd"]), "avg": f(sum(sharpes) / len(sharpes), "num"), "pos": sum(x > 0 for x in sharpes)})

    reasons = analytics.exit_reasons(final.trades).round(3)
    lo, hi = analytics.bootstrap_mean_ci(final.trades.r_net)
    fs = stats(final)

    summary = {"original": ORIGINAL, "steps": step_rows, "split": str(split.date()), "split_rows": split_rows,
               "markets": mrows, "stop_sensitivity": srows, "final": fs, "ci_r": [lo, hi], "counters": final.counters}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=str))

    report = f"""# Trend following with pyramiding: full results

Generated by `run_trend.py` from the Kaggle "global financial markets 2000 to now" daily file
(Yahoo Finance prices, price index only: no dividends). S&P 500: {sp.index[0].date()} to {sp.index[-1].date()}, {len(sp):,} days.

Assumptions: ${CAPITAL:,} account, 2% of equity risked per trade, notional capped at {MAX_LEVERAGE:g}x equity,
1 bp fee and 5 bp slippage per fill, stops are real stop orders (gaps fill at the open).

## From the reported result to a realistic one (S&P 500)

![steps](steps.png)

{table(step_rows, [("label", "Step"), ("trades", "Trades"), ("win", "Win rate"), ("cagr", "CAGR"), ("sharpe", "Sharpe"), ("mdd", "Max drawdown"), ("lev", "Avg leverage when invested")])}

Average R per trade after costs: {fs['exp_r']:+.2f} (95% CI {lo:+.2f} to {hi:+.2f}). In the market {fs['exposure']:.0%} of days.

## In-sample and out-of-sample (S&P 500, split at {split.date()})

{table(split_rows, [("label", ""), ("trades", "Trades"), ("exp", "Avg R"), ("cagr", "CAGR"), ("sharpe", "Sharpe"), ("mdd", "Max DD"), ("bh", "Buy & hold CAGR"), ("bhs", "B&H Sharpe"), ("bhdd", "B&H max DD")])}

![equity](equity_sp500.png)

## The same rules on eight markets

![markets](markets.png)

{table(mrows, [("market", "Market"), ("period", "Years"), ("trades", "Trades"), ("win", "Win rate"), ("exp", "Avg R"), ("cagr", "CAGR"), ("sharpe", "Sharpe"), ("mdd", "Max DD"), ("expo", "Time in market"), ("bh", "B&H CAGR"), ("bhs", "B&H Sharpe")])}

## Stop width (sensitivity only, not used to pick parameters)

{table(srows, [("k", "Initial stop"), ("trades", "S&P trades"), ("win", "S&P win rate"), ("cagr", "S&P CAGR"), ("sharpe", "S&P Sharpe"), ("mdd", "S&P max DD"), ("avg", "Avg Sharpe, 8 markets"), ("pos", "Markets with Sharpe > 0")])}

## How S&P trades ended

{reasons.to_markdown()}

![r](r_distribution.png)

Engine counters: {final.counters}
"""
    (OUT / "REPORT.md").write_text(report)
    print(report)


if __name__ == "__main__":
    main()
