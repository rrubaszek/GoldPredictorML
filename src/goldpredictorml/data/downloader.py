import pandas as pd
from yfinance import download

from goldpredictorml.config import DataConfig


def run(config: DataConfig) -> pd.DataFrame:
    df: pd.DataFrame = download(
        tickers=config.tickers,
        start=config.start.isoformat(),
        end=config.end.isoformat(),
    )
    if df is None:
        raise RuntimeError(f"yfinance returned no data for {config.tickers}")
    return df
