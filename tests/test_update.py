from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from goldpredictorml.config import DataConfig, Market
from goldpredictorml.data import store
from goldpredictorml.data.sources import yahoo_to_long
from goldpredictorml.data.update import Fetch, update

TICKERS = ["BTC-USD", "GC=F"]
YAHOO_COLUMNS = ["Adj Close", "Close", "Dividends", "High", "Low", "Open", "Stock Splits", "Volume"]


def make_wide(close_shift: float = 0.0) -> pd.DataFrame:
    """Same shape as yfinance.download: (Price, Ticker) columns, Date index.

    Friday 2025-01-03 and Saturday 2025-01-04: BTC trades on Saturday, gold does not.
    """
    dates = pd.DatetimeIndex(["2025-01-03", "2025-01-04"], name="Date")
    columns = pd.MultiIndex.from_product([YAHOO_COLUMNS, TICKERS], names=["Price", "Ticker"])
    values = np.arange(2 * len(columns), dtype=float).reshape(2, len(columns)) + 1.0
    wide = pd.DataFrame(values, index=dates, columns=columns)
    wide[("Close", "GC=F")] += close_shift
    wide.loc["2025-01-04", (slice(None), "GC=F")] = np.nan
    return wide


def fake_fetch(wide: pd.DataFrame) -> Fetch:
    def fetch(tickers: list[str], start: date, end: date) -> pd.DataFrame:
        return yahoo_to_long(wide)

    return fetch


@pytest.fixture
def config(tmp_path: Path) -> DataConfig:
    return DataConfig(
        tickers={"BTC-USD": "crypto", "GC=F": "cme"},
        markets={
            "crypto": Market(timezone="UTC", close=timedelta(hours=24)),
            "cme": Market(timezone="America/New_York", close=timedelta(hours=17)),
        },
        start=date(2025, 1, 1),
        end=None,
        dataset_raw=tmp_path / "dataset" / "raw.csv",
        dataset_clean=tmp_path / "dataset" / "clean.csv",
    )


# --- yahoo_to_long -------------------------------------------------------------------------


def test_yahoo_to_long_drops_closed_market_days_and_adj_close() -> None:
    long = yahoo_to_long(make_wide())
    assert list(long.columns) == [*store.KEY, *store.VALUE_COLUMNS]
    assert len(long) == 3
    assert set(long.loc[long["date"] == "2025-01-04", "source"]) == {"BTC-USD"}


def test_yahoo_to_long_adds_missing_action_columns() -> None:
    wide = make_wide().drop(columns=["Dividends", "Stock Splits"], level="Price")
    long = yahoo_to_long(wide)
    assert (long[["dividends", "stock_splits"]] == 0.0).all().all()


# --- update --------------------------------------------------------------------------------


def test_update_skips_bars_whose_market_is_still_open(config: DataConfig) -> None:
    # Saturday 12:00 UTC: Friday's gold bar is final, Saturday's BTC bar is not.
    as_of = datetime(2025, 1, 4, 12, 0, tzinfo=UTC)
    added = update(config, as_of, fetch=fake_fetch(make_wide()))
    assert set(zip(added["date"].dt.strftime("%m-%d"), added["source"], strict=True)) == {
        ("01-03", "BTC-USD"),
        ("01-03", "GC=F"),
    }


def test_update_twice_appends_nothing_new(config: DataConfig) -> None:
    as_of = datetime(2025, 1, 10, tzinfo=UTC)
    update(config, as_of, fetch=fake_fetch(make_wide()))
    first = config.dataset_raw.read_text()

    added = update(config, as_of + timedelta(days=1), fetch=fake_fetch(make_wide()))

    assert added.empty
    assert config.dataset_raw.read_text() == first


def test_update_appends_correction_and_keeps_old_version(config: DataConfig) -> None:
    first_run = datetime(2025, 1, 10, tzinfo=UTC)
    second_run = datetime(2025, 2, 1, tzinfo=UTC)
    update(config, first_run, fetch=fake_fetch(make_wide()))
    update(config, second_run, fetch=fake_fetch(make_wide(close_shift=5.0)))

    def gold_close(as_of: datetime) -> float:
        df = store.read_as_of(config.dataset_raw, as_of)
        return float(df.loc[df["source"] == "GC=F", "close"].item())

    assert gold_close(second_run) - gold_close(first_run) == 5.0


def test_update_fails_on_ticker_without_prices(config: DataConfig) -> None:
    wide = make_wide()
    wide.loc[:, (slice(None), "GC=F")] = np.nan
    with pytest.raises(RuntimeError, match="GC=F"):
        update(config, datetime(2025, 1, 10, tzinfo=UTC), fetch=fake_fetch(wide))
