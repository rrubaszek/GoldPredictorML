"""Download the configured tickers and append new versions to the store (ADR-001)."""

from collections.abc import Callable
from datetime import date, datetime, timedelta

import pandas as pd

from goldpredictorml.config import DataConfig
from goldpredictorml.data import store
from goldpredictorml.data.sources import fetch_yahoo

Fetch = Callable[[list[str], date, date], pd.DataFrame]


def check_tickers(fresh: pd.DataFrame, tickers: list[str]) -> None:
    """Fail if a ticker came back without prices; yfinance only logs such failures."""
    with_data = set(fresh.loc[fresh["close"].notna(), "source"])
    missing = [t for t in tickers if t not in with_data]
    if missing:
        raise RuntimeError(f"no prices for: {missing}")


def update(config: DataConfig, as_of: datetime, fetch: Fetch = fetch_yahoo) -> pd.DataFrame:
    """Download as of as_of and append what changed; returns the appended rows."""
    tickers = list(config.tickers)
    end = config.end or (as_of.date() + timedelta(days=1))
    fresh = fetch(tickers, config.start, end)

    markets = {ticker: config.market_of(ticker) for ticker in tickers}
    fresh["published_at"] = store.publication_times(fresh, markets)
    # A bar whose market has not closed yet is still moving: it is not a fact yet.
    fresh = fresh[fresh["published_at"] <= store.to_utc(as_of)]
    check_tickers(fresh, tickers)

    added = store.versions_to_append(store.load(config.dataset_raw), fresh, as_of)
    store.append(config.dataset_raw, added)
    return added
