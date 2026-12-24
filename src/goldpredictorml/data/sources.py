"""Data sources: the only module that talks to the network (ADR-002)."""

from datetime import date

import pandas as pd
from yfinance import download

from goldpredictorml.data.store import KEY, VALUE_COLUMNS

YAHOO_COLUMNS = {
    "Open": "open",
    "High": "high",
    "Low": "low",
    "Close": "close",
    "Volume": "volume",
    "Dividends": "dividends",
    "Stock Splits": "stock_splits",
}


def fetch_yahoo(tickers: list[str], start: date, end: date) -> pd.DataFrame:
    """Daily bars from start to end (exclusive) as rows: date, source, *VALUE_COLUMNS."""
    wide: pd.DataFrame | None = download(
        tickers=tickers,
        start=start.isoformat(),
        end=end.isoformat(),
        interval="1d",
        auto_adjust=False,  # adjusted prices change with every dividend
        actions=True,
        progress=False,
    )
    if wide is None or wide.empty:
        raise RuntimeError(f"yfinance returned no data for {tickers}")
    return yahoo_to_long(wide)


def yahoo_to_long(wide: pd.DataFrame) -> pd.DataFrame:
    """Turn yfinance's (Price, Ticker) columns into one row per date and ticker."""
    long = wide.stack(level="Ticker")
    # Each market keeps its own calendar (BTC trades on weekends, stocks do not), so
    # stacking creates rows with no data at all for tickers closed that day.
    long = long.dropna(how="all")
    long = long.reset_index().rename_axis(columns=None)
    long = long.rename(columns={"Date": "date", "Ticker": "source", **YAHOO_COLUMNS})
    for column in ("dividends", "stock_splits"):
        if column not in long:  # yfinance omits them when no ticker ever had an action
            long[column] = 0.0
    return long[[*KEY, *VALUE_COLUMNS]].sort_values(KEY).reset_index(drop=True)
