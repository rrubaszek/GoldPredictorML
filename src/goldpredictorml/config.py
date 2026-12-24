import tomllib
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

DEFAULT_CONFIG_PATH = Path("config.toml")


@dataclass(frozen=True)
class Market:
    timezone: str
    close: timedelta  # local closing time as an offset from midnight; 24:00 = end of day


@dataclass(frozen=True)
class DataConfig:
    tickers: dict[str, str]  # ticker -> market name
    markets: dict[str, Market]
    start: date
    end: date | None  # exclusive; None means up to the run's as_of date
    dataset_raw: Path
    dataset_clean: Path

    def market_of(self, ticker: str) -> Market:
        return self.markets[self.tickers[ticker]]


def parse_close(text: str) -> timedelta:
    hours, minutes = (int(part) for part in text.split(":"))
    if not (0 <= hours <= 24 and 0 <= minutes < 60) or (hours == 24 and minutes):
        raise ValueError(f"closing time must be HH:MM between 00:00 and 24:00, got {text!r}")
    return timedelta(hours=hours, minutes=minutes)


def load_config(path: Path = DEFAULT_CONFIG_PATH) -> DataConfig:
    with path.open("rb") as f:
        raw = tomllib.load(f)
    data = raw["data"]

    markets = {}
    for name, market in data["markets"].items():
        ZoneInfo(market["timezone"])  # fail early on a misspelled time zone
        markets[name] = Market(timezone=market["timezone"], close=parse_close(market["close"]))

    tickers = dict(data["tickers"])
    unknown = {ticker: market for ticker, market in tickers.items() if market not in markets}
    if unknown:
        raise ValueError(f"tickers with an undefined market: {unknown}")

    # Resolve relative paths against the config file's directory, not the current
    # working directory, so the pipeline writes to the same place wherever it is run from.
    base = path.resolve().parent
    return DataConfig(
        tickers=tickers,
        markets=markets,
        start=data["start"],
        end=data.get("end"),
        dataset_raw=base / data["dataset_raw"],
        dataset_clean=base / data["dataset_clean"],
    )
