import pandas as pd
from yfinance import download

from goldpredictorml.config import DataConfig


def run(config: DataConfig) -> pd.DataFrame:
    df = download(
        tickers=config.tickers,
        start=config.start.isoformat(),
        end=config.end.isoformat(),
    )
    return df