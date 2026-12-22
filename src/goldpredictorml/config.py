import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class DataConfig:
    tickers: list[str]
    start: date
    end: date


def load_config(path: Path = Path("config.toml")) -> DataConfig:
    with path.open("rb") as f:
        raw = tomllib.load(f)
    return DataConfig(**raw["data"])
