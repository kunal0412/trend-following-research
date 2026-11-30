"""Daily bars for one market from the Kaggle 'global financial markets 2000 to now' file."""

from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data" / "global_financial_markets_2000_Now.csv"


def load_all(path=DATA) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y")   # day-month-year
    return df


def market(df: pd.DataFrame, name: str) -> pd.DataFrame:
    m = df[df.asset_name == name].set_index("date").sort_index()
    m = m[~m.index.duplicated(keep="last")][["open", "high", "low", "close", "volume"]].astype(float)
    m = m[(m[["open", "high", "low", "close"]] > 0).all(axis=1)]
    hi = m[["open", "high", "low", "close"]].max(axis=1)
    lo = m[["open", "high", "low", "close"]].min(axis=1)
    return m.assign(high=hi, low=lo)
