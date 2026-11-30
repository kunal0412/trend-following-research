# SPY intraday trend following, with an Alpaca paper-trading loop

A second trend-following system, this time intraday: SPY on 15-minute bars, taken from backtest to a live
paper-trading loop on the Alpaca broker API.

- **Signal:** long when EMA 100 is above EMA 200, confirmed by ATR (volatility), Stochastic RSI and a
  short-term / long-term price-ratio filter; exit on a reversal or when momentum or volatility fades.
- **Sizing:** Kelly criterion; 0.1% slippage on strategy returns.
- **Live loop:** `notebooks/live.ipynb` and `notebooks/live_data.ipynb` pull bars, compute the signal and send
  paper orders through Alpaca's REST API (written for Google Colab).

Results as recorded in `notebooks/backtest.ipynb`: 144% cumulative return, Sharpe 1.51, maximum drawdown 21%.
These are the notebook's numbers; they have not been re-run on [backtest-engine](https://github.com/kunal0412/backtest-engine)
yet, because the bars come from Alpaca and need API keys.

![equity](results/cumm_returns.png)

Keys are read from the environment (`ALPACA_API_KEY`, `ALPACA_SECRET_KEY`) or from Colab secrets, never stored in code.
