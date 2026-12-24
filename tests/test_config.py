from datetime import date, timedelta
from pathlib import Path

import pytest

from goldpredictorml.config import load_config, parse_close

CONFIG_TOML = """
[data]
start = 2025-01-01
{end}
dataset_raw = "dataset/raw.csv"
dataset_clean = "dataset/clean.csv"

[data.tickers]
"GC=F" = "{market}"

[data.markets]
cme = {{ timezone = "{timezone}", close = "17:00" }}
"""


def write_config(
    tmp_path: Path, end: str = "", market: str = "cme", timezone: str = "America/New_York"
) -> Path:
    path = tmp_path / "config.toml"
    path.write_text(CONFIG_TOML.format(end=end, market=market, timezone=timezone))
    return path


def test_load_config_resolves_paths_next_to_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = write_config(tmp_path, end="end = 2025-06-01")
    monkeypatch.chdir("/")
    config = load_config(path)
    assert config.dataset_raw == tmp_path.resolve() / "dataset" / "raw.csv"
    assert config.end == date(2025, 6, 1)
    assert config.market_of("GC=F").close == timedelta(hours=17)


def test_end_is_optional(tmp_path: Path) -> None:
    assert load_config(write_config(tmp_path)).end is None


def test_ticker_with_undefined_market_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="GC=F"):
        load_config(write_config(tmp_path, market="nope"))


def test_misspelled_timezone_is_refused(tmp_path: Path) -> None:
    with pytest.raises(Exception, match="Nowhere"):
        load_config(write_config(tmp_path, timezone="America/Nowhere"))


@pytest.mark.parametrize(("text", "hours"), [("00:00", 0), ("16:15", 16.25), ("24:00", 24)])
def test_parse_close(text: str, hours: float) -> None:
    assert parse_close(text) == timedelta(hours=hours)


@pytest.mark.parametrize("text", ["24:30", "25:00", "12:60"])
def test_parse_close_rejects_invalid(text: str) -> None:
    with pytest.raises(ValueError, match="closing time"):
        parse_close(text)
