# Trend following with pyramiding: S&P 500 and seven other markets

[![tests](https://github.com/kunal0412/trend-following-research/actions/workflows/tests.yml/badge.svg)](https://github.com/kunal0412/trend-following-research/actions/workflows/tests.yml)

My long-only trend system on daily S&P 500 data (2000–2026) cuts losers at one ATR and adds to winners at every
+1R. The original backtest reported **30.9% a year** with a 12.7% maximum drawdown. Re-run on
[backtest-engine](https://github.com/kunal0412/backtest-engine), with correct accounting, it makes **0.1% a year**
against 6.1% for simply holding the index.

![steps](results/steps.png)

## Why the original number was wrong

The rules did not change. The bookkeeping did:

1. **Pyramid adds were booked at the first entry price.** A unit bought after a +3R move was counted as if bought
   at the start, so every add showed a large profit it never had. Here each add is a separate fill at its own price.
2. **No cap on position size.** With 2% risk and a one-ATR stop, the first unit alone is typically about 2x equity, and adds
   stacked up to 11.8x. Here notional is capped at 2x, as a futures account would enforce.
3. **Equity was only updated when a trade closed,** so drawdowns inside open trades were invisible. Here equity is
   marked to market daily: the drawdown is 32%, not 12.7%.
4. **Stops checked the close but filled at the stop price,** even when the close was below it. Here the stop is a
   real stop order: touched intraday it fills at the stop, gapped through it fills at the open.

## Results (S&P 500, after 1 bp fees and 5 bp slippage per fill)

| | CAGR | Sharpe | Max drawdown | Time in market |
| --- | --- | --- | --- | --- |
| Trend pyramid, 2x cap | 0.1% | 0.04 | −32.0% | 15% |
| Buy and hold (price only) | 6.1% | 0.40 | −56.8% | 100% |

- 100 trades, 22% winners, average +0.03 R per trade (95% CI −0.30 to +0.39): indistinguishable from zero.
- Out-of-sample (May 2018 onward) it did better, +0.35 R and Sharpe 0.34, but still well behind buy and hold (Sharpe 0.69).
- The one-ATR stop is the weak point: 98 of 100 trades ended on the stop, half of them within a week (median 7 trading days). Wider stops help on
  every count (3 ATR: Sharpe 0.27 on the S&P), but I report this as sensitivity, not as a new strategy chosen after the fact.

## The same rules on eight markets

![markets](results/markets.png)

Gold is the only market where the system earned a clearly positive return (4.2% a year, Sharpe 0.44, +0.65 R a
trade), and even there holding gold did better (11.8% a year). Five of eight markets are near zero and FTSE 100 and
crude oil lose money. Long-only trend following on a single equity index mostly sits in cash and gives up the
equity premium; the classic case for trend following is a diversified, long-and-short futures portfolio, which
this is not.

Full tables: [results/REPORT.md](results/REPORT.md)

## Also here: SPY intraday trend following with live paper trading

[`spy-intraday/`](spy-intraday/) holds an intraday trend system on SPY (15-minute bars, EMA 100/200 with
volatility and momentum filters, Kelly sizing) and the notebooks that run it as a paper-trading loop on the
Alpaca API.

## The rules

- **Entry** (signal on the close, filled at the next open): EMA 10 > EMA 50, close > EMA 200, close above the
  highest high of the previous 10 days, 14-day ATR above 0.8% of price, Stochastic RSI below 0.8.
- **Risk:** 2% of equity; initial stop one ATR below the fill.
- **Pyramid:** each close another +1R above entry adds one more unit of the original size and raises the stop by 1R
  (the first raise moves it to break-even).
- **Exit:** the stop.

## What I would try next

- Long and short across a diversified futures basket with volatility-scaled positions, the setting where trend
  following has a long published record.
- Choose the stop width on a training period and test it on later data, rather than reading it off the table above.

## Run it

```bash
pip install -r requirements.txt
# put the data file described in data/README.md into data/
python run_trend.py      # about a minute
pytest -q tests
```

Limitations: Yahoo index prices without dividends (for both the strategy and buy and hold); no interest on idle
cash or financing cost on leverage; one parameter set from the original study.

Research only; not investment advice.
